use regex::Regex;
use std::sync::LazyLock;
use serenity::all::{Message, UserId};

static TRIGGER_REGEX: LazyLock<Regex> = LazyLock::new(|| {
    let words = [
        "denia",
        "bot",
        "ai",
        "assistant",
        "trợ lý",
        "cocolink",
        "qwen",
        "bé denia",
        "denia ơi",
        "bot ơi",
        "ai ơi",
        "cưng",
        "bé yêu",
        "em yêu",
        "em ơi",
        "nàng",
        "nhỏ",
        "cô bé",
        "denia à",
        "denia nè",
    ];
    let escaped: Vec<String> = words.iter().map(|w| regex::escape(w)).collect();
    let pattern = format!(r"(?i)\b({})\b", escaped.join("|"));
    Regex::new(&pattern).expect("invalid trigger regex")
});

pub fn should_respond(msg: &Message, bot_id: UserId) -> bool {
    if msg.author.bot {
        return false;
    }
    if msg.guild_id.is_none() {
        return true;
    }
    if msg.mentions.iter().any(|u| u.id == bot_id) {
        return true;
    }
    if let Some(reference) = &msg.referenced_message {
        if reference.author.id == bot_id {
            return true;
        }
    }
    TRIGGER_REGEX.is_match(&msg.content)
}
