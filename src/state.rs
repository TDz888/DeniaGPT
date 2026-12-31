use std::collections::{HashMap, VecDeque};
use tokio::sync::Mutex;
use serenity::all::ChannelId;

#[derive(Clone, Debug)]
pub struct StoredMessage {
    pub role: String,
    pub content: String,
}

pub struct MemoryStore {
    channels: Mutex<HashMap<ChannelId, VecDeque<StoredMessage>>>,
    max_len: usize,
}

impl MemoryStore {
    pub fn new(max_len: usize) -> Self {
        Self {
            channels: Mutex::new(HashMap::new()),
            max_len,
        }
    }

    pub async fn append(&self, channel_id: ChannelId, role: &str, content: &str) {
        let mut guard = self.channels.lock().await;
        let deque = guard
            .entry(channel_id)
            .or_insert_with(|| VecDeque::with_capacity(self.max_len));
        if deque.len() >= self.max_len {
            deque.pop_front();
        }
        deque.push_back(StoredMessage {
            role: role.to_string(),
            content: content.to_string(),
        });
    }

    pub async fn snapshot(&self, channel_id: ChannelId) -> Vec<StoredMessage> {
        let guard = self.channels.lock().await;
        guard
            .get(&channel_id)
            .map(|d| d.iter().cloned().collect())
            .unwrap_or_default()
    }

    pub async fn clear(&self, channel_id: ChannelId) {
        let mut guard = self.channels.lock().await;
        guard.remove(&channel_id);
    }

    pub async fn count(&self, channel_id: ChannelId) -> usize {
        let guard = self.channels.lock().await;
        guard.get(&channel_id).map(|d| d.len()).unwrap_or(0)
    }
}
