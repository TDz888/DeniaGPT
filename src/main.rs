mod ai;
mod commands;
mod config;
mod prompt;
mod scheduler;
mod state;
mod tools;
mod trigger;

use std::sync::Arc;
use std::time::{Duration, SystemTime, UNIX_EPOCH};
use tokio::sync::RwLock;
use serenity::all::{CreateMessage, Message, ReactionType};
use tracing_subscriber::{fmt, EnvFilter};

use ai::{AIClient, ChatMessage, Completion};
use config::Config;
use state::MemoryStore;
use tools::ToolRegistry;

pub type PoiseError = Box<dyn std::error::Error + Send + Sync>;

pub struct Data {
    pub config: Arc<RwLock<Config>>,
    pub memory: Arc<MemoryStore>,
    pub ai: Arc<AIClient>,
    pub tools: Arc<ToolRegistry>,
    pub prompt_template: String,
}

const CUTE_EMOJIS: &[&str] = &[
    "🌸", "💕", "✨", "🎀", "🌷", "💖", "🩷", "🌺", "🍡", "🧸", "🌙", "⭐",
];
const MAX_TURNS: usize = 10;

pub fn smart_split(text: &str, limit: usize) -> Vec<String> {
    if text.is_empty() {
        return Vec::new();
    }
    let mut chunks = Vec::new();
    let mut s = text;
    while s.len() > limit {
        let mut split_at = s[..limit].rfind('\n').unwrap_or(limit);
        if split_at == limit || split_at == 0 {
            split_at = s[..limit].rfind(' ').unwrap_or(limit);
        }
        if split_at == 0 {
            split_at = limit;
        }
        while split_at > 0 && !s.is_char_boundary(split_at) {
            split_at -= 1;
        }
        chunks.push(s[..split_at].trim().to_string());
        s = s[split_at..].trim_start();
    }
    if !s.is_empty() {
        chunks.push(s.to_string());
    }
    chunks
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    dotenvy::dotenv().ok();
    fmt()
        .with_env_filter(
            EnvFilter::try_from_default_env().unwrap_or_else(|_| EnvFilter::new("info")),
        )
        .init();

    let cfg = Config::load()?;
    let admin_id = cfg.admin_id;
    tracing::info!("Starting DeniaGPT (admin_id={})", admin_id);

    let config = Arc::new(RwLock::new(cfg));
    let memory = Arc::new(MemoryStore::new(20));
    let ai = Arc::new(AIClient::new());
    let tools = Arc::new(ToolRegistry::new(config.clone(), admin_id));
    let prompt_template = prompt::SYSTEM_PROMPT_TEMPLATE.to_string();

    let framework_result = poise::Framework::builder()
        .options(poise::FrameworkOptions {
            commands: vec![
                commands::status(),
                commands::changeapikey(),
                commands::clearmemory(),
            ],
            event_handler: |ctx, event, _framework, data| {
                Box::pin(async move {
                    if let poise::Event::Message { new_message } = event {
                        if new_message.author.bot {
                            return Ok(());
                        }
                        let bot_id = ctx.cache().current_user().id;
                        if !trigger::should_respond(new_message, bot_id) {
                            return Ok(());
                        }
                        if let Err(e) = handle_message(ctx, new_message, data).await {
                            tracing::error!("handle_message error: {}", e);
                        }
                    }
                    Ok(())
                })
            },
            ..Default::default()
        })
        .setup(move |ctx, _ready, framework| {
            Box::pin(async move {
                poise::builtins::register_globally(ctx, &framework.options().commands).await?;
                tracing::info!("Slash commands registered");

                let http = ctx.http.clone();
                let ai_sched = ai.clone();
                let config_sched = config.clone();
                let prompt_sched = prompt_template.clone();
                tokio::spawn(async move {
                    if let Err(e) =
                        scheduler::run_scheduler(http, admin_id, ai_sched, config_sched, prompt_sched).await
                    {
                        tracing::error!("scheduler error: {}", e);
                    }
                });

                Ok(Data { config, memory, ai, tools, prompt_template })
            })
        })
        .build();

    framework_result.await?;
    Ok(())
}

async fn handle_message(
    ctx: &poise::Context<'_, Data, PoiseError>,
    msg: &Message,
    data: &Data,
) -> Result<(), PoiseError> {
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_nanos() as usize;
    let emoji = CUTE_EMOJIS[now % CUTE_EMOJIS.len()];
    let _ = msg
        .add_reaction(ctx.http(), ReactionType::Unicode(emoji.to_string()))
        .await;

    let bot_id = ctx.cache().current_user().id;
    let user_content = msg
        .content
        .replace(&format!("<@{}>", bot_id.get()), "")
        .trim()
        .to_string();
    if user_content.is_empty() {
        return Ok(());
    }

    data.memory.append(msg.channel_id, "user", &user_content).await;
    let memory_count = data.memory.count(msg.channel_id).await;

    let admin_id = data.config.read().await.admin_id;
    let system = prompt::build_prompt(&data.prompt_template, admin_id, memory_count);
    let mut messages = vec![ChatMessage::system(system)];
    for sm in data.memory.snapshot(msg.channel_id).await {
        messages.push(ChatMessage {
            role: sm.role,
            content: Some(sm.content),
            tool_calls: None,
            tool_call_id: None,
        });
    }

    let tool_schemas = data.tools.schemas();
    let mut final_text = "Em chưa kịp hoàn thành, bạn thử lại nha".to_string();

    for _turn in 0..MAX_TURNS {
        let cfg = data.config.read().await.clone();
        match data.ai.complete(&cfg, &messages, Some(&tool_schemas)).await {
            Ok(Completion::Text(t)) => {
                final_text = t;
                break;
            }
            Ok(Completion::ToolCalls(calls)) => {
                let tc_json: Vec<serde_json::Value> = calls
                    .iter()
                    .map(|c| {
                        serde_json::json!({
                            "id": c.id,
                            "type": "function",
                            "function": {
                                "name": c.name,
                                "arguments": serde_json::to_string(&c.arguments)
                                    .unwrap_or_else(|_| "{}".to_string())
                            }
                        })
                    })
                    .collect();
                messages.push(ChatMessage::assistant_with_tools(tc_json));
                for call in calls {
                    let result = data
                        .tools
                        .execute(&call.name, call.arguments, msg.author.id)
                        .await
                        .unwrap_or_else(|e| format!("Error: {}", e));
                    messages.push(ChatMessage::tool_result(call.id, result));
                }
            }
            Err(e) => {
                tracing::error!("AI error: {}", e);
                final_text =
                    "Em không kết nối được với bộ não rồi, bạn thử lại sau chút nha 🥺".to_string();
                break;
            }
        }
    }

    data.memory.append(msg.channel_id, "assistant", &final_text).await;

    for chunk in smart_split(&final_text, 1900) {
        let builder = CreateMessage::new().content(chunk);
        if let Err(e) = msg.reply(ctx.http(), builder).await {
            tracing::warn!("reply failed: {}", e);
            break;
        }
    }

    Ok(())
}
