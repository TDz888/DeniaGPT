use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::time::Duration;

use crate::config::Config;

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct ChatMessage {
    pub role: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub content: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub tool_calls: Option<Vec<Value>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub tool_call_id: Option<String>,
}

impl ChatMessage {
    pub fn system(c: impl Into<String>) -> Self {
        Self {
            role: "system".into(),
            content: Some(c.into()),
            tool_calls: None,
            tool_call_id: None,
        }
    }
    pub fn user(c: impl Into<String>) -> Self {
        Self {
            role: "user".into(),
            content: Some(c.into()),
            tool_calls: None,
            tool_call_id: None,
        }
    }
    pub fn assistant_with_tools(tool_calls: Vec<Value>) -> Self {
        Self {
            role: "assistant".into(),
            content: None,
            tool_calls: Some(tool_calls),
            tool_call_id: None,
        }
    }
    pub fn tool_result(tool_call_id: impl Into<String>, content: impl Into<String>) -> Self {
        Self {
            role: "tool".into(),
            content: Some(content.into()),
            tool_calls: None,
            tool_call_id: Some(tool_call_id.into()),
        }
    }
}

pub enum Completion {
    Text(String),
    ToolCalls(Vec<ToolCallRequest>),
}

pub struct ToolCallRequest {
    pub id: String,
    pub name: String,
    pub arguments: Value,
}

pub struct AIClient {
    http: reqwest::Client,
}

impl AIClient {
    pub fn new() -> Self {
        let http = reqwest::Client::builder()
            .timeout(Duration::from_secs(60))
            .build()
            .expect("failed to build reqwest client");
        Self { http }
    }

    pub async fn complete(
        &self,
        config: &Config,
        messages: &[ChatMessage],
        tools: Option<&[Value]>,
    ) -> Result<Completion, String> {
        let url = format!("{}{}", config.ai_base_url, config.ai_path);
        let mut payload = serde_json::json!({
            "model": config.ai_model,
            "messages": messages,
        });
        if let Some(t) = tools {
            payload["tools"] = serde_json::json!(t);
        }

        let mut last_err = String::new();
        for attempt in 0..3u32 {
            match self
                .http
                .post(&url)
                .header("Authorization", format!("Bearer {}", config.ai_api_key))
                .header("Content-Type", "application/json")
                .json(&payload)
                .send()
                .await
            {
                Ok(resp) => {
                    if !resp.status().is_success() {
                        let text = resp.text().await.unwrap_or_default();
                        last_err = format!(
                            "AI API {}: {}",
                            resp.status(),
                            text.chars().take(200).collect::<String>()
                        );
                    } else {
                        let json: Value = resp
                            .json()
                            .await
                            .map_err(|e| format!("parse error: {}", e))?;
                        let choice = json["choices"]
                            .get(0)
                            .ok_or_else(|| "no choices".to_string())?;
                        let message = &choice["message"];

                        if let Some(tool_calls) = message["tool_calls"].as_array() {
                            if !tool_calls.is_empty() {
                                let mut calls = Vec::new();
                                for tc in tool_calls {
                                    let id = tc["id"].as_str().unwrap_or("").to_string();
                                    let name =
                                        tc["function"]["name"].as_str().unwrap_or("").to_string();
                                    let args_str = tc["function"]["arguments"]
                                        .as_str()
                                        .unwrap_or("{}");
                                    let arguments: Value =
                                        serde_json::from_str(args_str).unwrap_or(Value::Null);
                                    calls.push(ToolCallRequest {
                                        id,
                                        name,
                                        arguments,
                                    });
                                }
                                return Ok(Completion::ToolCalls(calls));
                            }
                        }

                        if let Some(content) = message["content"].as_str() {
                            return Ok(Completion::Text(content.to_string()));
                        }
                        last_err = "empty response".to_string();
                    }
                }
                Err(e) => {
                    last_err = format!("network error: {}", e);
                }
            }
            if attempt < 2 {
                tokio::time::sleep(Duration::from_secs(2u64.pow(attempt))).await;
            }
        }
        Err(last_err)
    }
}
