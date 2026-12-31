use crate::{Data, PoiseError};

#[poise::command(
    slash_command,
    description = "Xoá bộ nhớ hội thoại kênh này (Admin only)"
)]
pub async fn clearmemory(
    ctx: poise::ApplicationContext<'_, Data, PoiseError>,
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
    let channel_id = ctx.channel_id();
    ctx.data().memory.clear(channel_id).await;
    ctx.send(
        poise::CreateReply::default()
            .content("Đã xoá bộ nhớ kênh này ✅")
            .ephemeral(true),
    )
    .await?;
    Ok(())
}
