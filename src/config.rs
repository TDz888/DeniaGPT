use std::fs;
use std::path::PathBuf;
use serde::Deserialize;

#[derive(Clone, Debug)]
pub struct Config {
    pub discord_token: String,
    pub ai_api_key: String,
    pub ai_base_url: String,
    pub ai_model: String,
    pub ai_path: String,
    pub admin_id: u64,
    pub tavily_key: Option<String>,
}

#[derive(Deserialize)]
struct ConfigFile {
    #[serde(rename = "AI_API_KEY")]
    ai_api_key: Option<String>,
    #[serde(rename = "AI_BASE_URL")]
    ai_base_url: Option<String>,
    #[serde(rename = "AI_MODEL")]
    ai_model: Option<String>,
    #[serde(rename = "AI_PATH")]
    ai_path: Option<String>,
}

impl Config {
    pub fn load() -> Result<Self, Box<dyn std::error::Error + Send + Sync>> {
        let discord_token =
            std::env::var("DISCORD_TOKEN").map_err(|_| "DISCORD_TOKEN is required")?;
        let ai_api_key = std::env::var("AI_API_KEY").map_err(|_| "AI_API_KEY is required")?;
        let ai_base_url = std::env::var("AI_BASE_URL")
            .unwrap_or_else(|_| "https://100milionseek.top/v1".to_string());
        let ai_model = std::env::var("AI_MODEL")
            .unwrap_or_else(|_| "deepseek-v4.1-flash-free".to_string());
        let ai_path =
            std::env::var("AI_PATH").unwrap_or_else(|_| "/chat/completions".to_string());
        let admin_id = std::env::var("ADMIN_ID")
            .map_err(|_| "ADMIN_ID is required")?
            .parse::<u64>()
            .map_err(|_| "ADMIN_ID must be a valid u64")?;
        let tavily_key = std::env::var("TAVILY_API_KEY").ok();

        let mut cfg = Config {
            discord_token,
            ai_api_key,
            ai_base_url: ai_base_url.trim_end_matches('/').to_string(),
            ai_model,
            ai_path,
            admin_id,
            tavily_key,
        };

        if PathBuf::from("config.json").exists() {
            if let Ok(content) = fs::read_to_string("config.json") {
                if let Ok(file_cfg) = serde_json::from_str::<ConfigFile>(&content) {
                    if let Some(k) = file_cfg.ai_api_key {
                        cfg.ai_api_key = k;
                    }
                    if let Some(u) = file_cfg.ai_base_url {
                        cfg.ai_base_url = u.trim_end_matches('/').to_string();
                    }
                    if let Some(m) = file_cfg.ai_model {
                        cfg.ai_model = m;
                    }
                    if let Some(p) = file_cfg.ai_path {
                        cfg.ai_path = p;
                    }
                }
            }
        }

        Ok(cfg)
    }

    pub fn save(&self) -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
        let file = ConfigFile {
            ai_api_key: Some(self.ai_api_key.clone()),
            ai_base_url: Some(self.ai_base_url.clone()),
            ai_model: Some(self.ai_model.clone()),
            ai_path: Some(self.ai_path.clone()),
        };
        let json = serde_json::to_string_pretty(&file)?;
        fs::write("config.json", json)?;
        Ok(())
    }
}
