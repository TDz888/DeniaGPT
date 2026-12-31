use serde::Deserialize;
use std::time::Duration;

#[derive(Deserialize)]
struct TavilyResponse {
    answer: Option<String>,
    results: Vec<TavilyResult>,
}

#[derive(Deserialize)]
struct TavilyResult {
    url: String,
    title: String,
    content: String,
}

pub struct SearchTool {
    http: reqwest::Client,
}

impl SearchTool {
    pub fn new() -> Self {
        let http = reqwest::Client::builder()
            .timeout(Duration::from_secs(20))
            .build()
            .expect("failed to build search http client");
        Self { http }
    }

    pub async fn execute(&self, query: &str, api_key: Option<&str>) -> Result<String, String> {
        let api_key = api_key.ok_or("search chưa được cấu hình (thiếu TAVILY_API_KEY)")?;
        if query.trim().is_empty() {
            return Err("query không được rỗng".into());
        }
        let query_clean: String = query.chars().take(400).collect();

        let body = serde_json::json!({
            "query": query_clean,
            "search_depth": "basic",
            "topic": "general",
            "max_results": 5,
            "include_answer": true,
            "include_raw_content": false
        });

        let resp = self
            .http
            .post("https://api.tavily.com/search")
            .header("Authorization", format!("Bearer {}", api_key))
            .header("Content-Type", "application/json")
            .json(&body)
            .send()
            .await
            .map_err(|e| format!("không kết nối được Tavily: {}", e))?;

        let status = resp.status();
        if status.as_u16() == 429 {
            return Err("đang bị giới hạn tìm kiếm, thử lại sau".into());
        }
        if !status.is_success() {
            if status.is_server_error() {
                tokio::time::sleep(Duration::from_secs(2)).await;
                let resp2 = self
                    .http
                    .post("https://api.tavily.com/search")
                    .header("Authorization", format!("Bearer {}", api_key))
                    .json(&body)
                    .send()
                    .await
                    .map_err(|e| format!("tavily retry error: {}", e))?;
                if !resp2.status().is_success() {
                    return Err(format!("tavily error: {}", resp2.status()));
                }
                let data: TavilyResponse = resp2
                    .json()
                    .await
                    .map_err(|e| format!("parse error: {}", e))?;
                return Ok(format_result(data));
            }
            return Err(format!("tavily error: {}", status));
        }

        let data: TavilyResponse = resp
            .json()
            .await
            .map_err(|e| format!("parse error: {}", e))?;
        Ok(format_result(data))
    }
}

fn format_result(data: TavilyResponse) -> String {
    let mut out = String::new();
    if let Some(answer) = &data.answer {
        out.push_str(&format!("Answer: {}\n", answer));
    } else {
        out.push_str("Answer: (không có)\n");
    }
    out.push_str("Sources:\n");
    if data.results.is_empty() {
        out.push_str("(không tìm thấy kết quả nào)\n");
    }
    for (i, r) in data.results.iter().enumerate() {
        let content: String = r.content.chars().take(600).collect();
        out.push_str(&format!(
            "[{}] {} — {}\n{}\n",
            i + 1,
            r.title,
            r.url,
            content
        ));
    }
    out
}
