use serenity::all::UserId;
use std::process::Stdio;
use std::time::Duration;
use tokio::process::Command;
use tokio::time::timeout;

pub struct ShellTool;

impl ShellTool {
    pub async fn execute(
        &self,
        command: &str,
        author_id: UserId,
        admin_id: u64,
    ) -> Result<String, String> {
        if author_id.get() != admin_id {
            return Err("chỉ Admin mới dùng được lệnh này".into());
        }
        if command.trim().is_empty() {
            return Err("command không được rỗng".into());
        }
        tracing::info!(user = author_id.get(), command = %command, "shell exec");

        let mut cmd = Command::new("sh");
        cmd.arg("-c").arg(command);
        cmd.stdout(Stdio::piped());
        cmd.stderr(Stdio::piped());
        cmd.kill_on_drop(true);

        let child = cmd.spawn().map_err(|e| format!("spawn error: {}", e))?;
        let output = match timeout(Duration::from_secs(30), child.wait_with_output()).await {
            Ok(Ok(o)) => o,
            Ok(Err(e)) => return Err(format!("wait error: {}", e)),
            Err(_) => return Err("lệnh quá 30 giây, đã bị dừng".into()),
        };

        let exit_code = output.status.code().unwrap_or(-1);
        let stdout = String::from_utf8_lossy(&output.stdout);
        let stderr = String::from_utf8_lossy(&output.stderr);

        let stdout_trunc = if stdout.len() > 16000 {
            format!("{}... (truncated)", &stdout[..16000])
        } else {
            stdout.to_string()
        };
        let stderr_trunc = if stderr.len() > 4000 {
            format!("{}... (truncated)", &stderr[..4000])
        } else {
            stderr.to_string()
        };

        Ok(format!(
            "Exit: {}\n── stdout ──\n{}\n── stderr ──\n{}",
            exit_code, stdout_trunc, stderr_trunc
        ))
    }
}
