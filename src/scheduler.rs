use std::sync::Arc;
use tokio::sync::RwLock;
use tokio_cron_scheduler::{Job, JobScheduler};
use chrono_tz::Asia::Ho_Chi_Minh;
use serenity::all::{Http, CreateMessage, UserId};

use crate::ai::{AIClient, ChatMessage, Completion};
use crate::config::Config;
use crate::{prompt, smart_split};

pub async fn run_scheduler(
    http: Arc<Http>,
    admin_id: u64,
    ai: Arc<AIClient>,
    config: Arc<RwLock<Config>>,
    prompt_template: String,
) -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let sched = JobScheduler::new().await?;

    let http_m = http.clone();
    let ai_m = ai.clone();
    let config_m = config.clone();
    let prompt_m = prompt_template.clone();
    let morning_job = Job::new_async_tz("0 15 6 * * *", Ho_Chi_Minh, move |_uuid, _l| {
        let http = http_m.clone();
        let ai = ai_m.clone();
        let config = config_m.clone();
        let prompt_template = prompt_m.clone();
        Box::pin(async move {
            if let Err(e) =
                send_dm(&http, admin_id, &ai, &config, &prompt_template, "morning").await
            {
                tracing::error!("morning DM failed: {}", e);
            }
        })
    })?;
    sched.add(morning_job).await?;

    let http_n = http.clone();
    let ai_n = ai.clone();
    let config_n = config.clone();
    let prompt_n = prompt_template.clone();
    let night_job = Job::new_async_tz("0 22 * * *", Ho_Chi_Minh, move |_uuid, _l| {
        let http = http_n.clone();
        let ai = ai_n.clone();
        let config = config_n.clone();
        let prompt_template = prompt_n.clone();
        Box::pin(async move {
            if let Err(e) =
                send_dm(&http, admin_id, &ai, &config, &prompt_template, "night").await
            {
                tracing::error!("night DM failed: {}", e);
            }
        })
    })?;
    sched.add(night_job).await?;

    sched.start().await?;
    tracing::info!("Scheduler started (06:15 & 22:00 VN)");
    Ok(())
}

async fn send_dm(
    http: &Http,
    admin_id: u64,
    ai: &AIClient,
    config: &Arc<RwLock<Config>>,
    prompt_template: &str,
    kind: &str,
) -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let user = http.get_user(UserId::new(admin_id)).await?;
    let dm = user.create_dm_channel(http).await?;

    let user_prompt = if kind == "morning" {
        "Viết một tin nhắn chào buổi sáng thật dễ thương, ấm áp, tối đa 2 câu, gửi cho Anh yêu của em."
    } else {
        "Viết một tin nhắn chúc ngủ ngon thật dễ thương, ấm áp, tối đa 2 câu, gửi cho Anh yêu của em."
    };

    let cfg = config.read().await.clone();
    let system = prompt::build_prompt(prompt_template, admin_id, 0);
    let messages = vec![ChatMessage::system(system), ChatMessage::user(user_prompt)];

    match ai.complete(&cfg, &messages, None).await {
        Ok(Completion::Text(text)) => {
            for chunk in smart_split(&text, 1900) {
                dm.send_message(http, CreateMessage::new().content(&chunk))
                    .await?;
            }
            tracing::info!("Sent {} DM", kind);
        }
        Ok(_) => tracing::warn!("Scheduled DM got non-text response"),
        Err(e) => tracing::error!("AI error in DM: {}", e),
    }
    Ok(())
}
