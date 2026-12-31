use crate::{Data, PoiseError};

#[poise::command(slash_command, description = "Đổi API key (Admin only)")]
pub async fn changeapikey(
    ctx: poise::ApplicationContext<'_, Data, PoiseError>,
    #[description = "API key mới"] api_key: Option<String>,
    #[description = "Base URL mới"] base_url: Option<String>,
    #[description = "Model mới"] model: Option<String>,
) -> Result<(), PoiseError> {
    let admin_id = ctx.data().config.read().await.admin_id;
    if ctx.author().id.get() != admin_id {
        ctx.send(
            poise::CreateReply::default()
                .content("Chỉ Admin mới dùng được lệnh này nha~")
                .ephemeral(true),
        )
        .await?;
        return Ok(());
    }

    let mut updated: Vec<&str> = Vec::new();
    {
        let mut cfg = ctx.data().config.write().await;
        if let Some(k) = api_key {
            cfg.ai_api_key = k;
            updated.push("API key");
        }
        if let Some(u) = base_url {
            cfg.ai_base_url = u.trim_end_matches('/').to_string();
            updated.push("Base URL");
        }
        if let Some(m) = model {
            cfg.ai_model = m;
            updated.push("Model");
        }
        if !updated.is_empty() {
            let _ = cfg.save();
        }
    }

    let msg = if updated.is_empty() {
        "Không có gì để cập nhật á~".to_string()
    } else {
        format!("Đã cập nhật: {} ✅", updated.join(", "))
    };
    ctx.send(poise::CreateReply::default().content(msg).ephemeral(true))
        .await?;
    Ok(())
}
