use crate::{Data, PoiseError};
use serenity::all::CreateEmbed;
use sysinfo::System;

#[poise::command(slash_command, description = "Xem trạng thái bot")]
pub async fn status(
    ctx: poise::ApplicationContext<'_, Data, PoiseError>,
) -> Result<(), PoiseError> {
    let ping = ctx.ping().await.as_millis();

    let mut sys = System::new();
    sys.refresh_cpu();
    sys.refresh_memory();
    let cpu = sys.global_cpu_usage();
    let total = sys.total_memory();
    let used = sys.used_memory();
    let ram_pct = if total > 0 {
        (used as f64 / total as f64) * 100.0
    } else {
        0.0
    };

    let key_ok = !ctx.data().config.read().await.ai_api_key.is_empty();

    let embed = CreateEmbed::new()
        .title("🌸 Denia Status")
        .colour(0x7375EE)
        .field("Ping", format!("{}ms", ping), true)
        .field("CPU", format!("{:.1}%", cpu), true)
        .field("RAM", format!("{:.1}%", ram_pct), true)
        .field("API Key", if key_ok { "✅" } else { "❌" }, true);

    ctx.send(
        poise::CreateReply::default()
            .embed(embed)
            .ephemeral(true),
    )
    .await?;

    Ok(())
}
