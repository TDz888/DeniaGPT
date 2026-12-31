pub mod search;
pub mod shell;

use serde_json::Value;
use std::sync::Arc;
use tokio::sync::RwLock;
use serenity::all::UserId;

use crate::config::Config;
use search::SearchTool;
use shell::ShellTool;

pub struct ToolRegistry {
    pub search: SearchTool,
    pub shell: ShellTool,
    pub config: Arc<RwLock<Config>>,
    pub admin_id: u64,
}

impl ToolRegistry {
    pub fn new(config: Arc<RwLock<Config>>, admin_id: u64) -> Self {
        Self {
            search: SearchTool::new(),
            shell: ShellTool,
            config,
            admin_id,
        }
    }

    pub fn schemas(&self) -> Vec<Value> {
        vec![
            serde_json::json!({
                "type": "function",
                "function": {
                    "name": "search",
                    "description": "Search the web using Tavily. Use when you need current information, recent events, or facts you're not sure about. Returns a concise answer plus a list of sources.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Search query"
                            }
                        },
                        "required": ["query"]
                    }
                }
            }),
            serde_json::json!({
                "type": "function",
                "function": {
                    "name": "execute_shell",
                    "description": "Execute a shell command on the bot's host. Only the Admin can use this. Runs with the permissions of the bot's container.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "command": {
                                "type": "string",
                                "description": "Shell command to execute"
                            }
                        },
                        "required": ["command"]
                    }
                }
            }),
        ]
    }

    pub async fn execute(
        &self,
        name: &str,
        args: Value,
        author_id: UserId,
    ) -> Result<String, String> {
        match name {
            "search" => {
                let query = args["query"].as_str().ok_or("missing query")?.to_string();
                let cfg = self.config.read().await;
                let key = cfg.tavily_key.clone();
                drop(cfg);
                self.search.execute(&query, key.as_deref()).await
            }
            "execute_shell" => {
                let cmd = args["command"]
                    .as_str()
                    .ok_or("missing command")?
                    .to_string();
                self.shell.execute(&cmd, author_id, self.admin_id).await
            }
            _ => Err(format!("unknown tool: {}", name)),
        }
    }
}
