# Stanley

**一边读报告一边说出想法的 3D 语音伙伴，同时也是 Claude Code / Codex 的脸、声音和记忆。**

选一个二次元 3D 人物（任意 VRM 都行），用中文、英文或中英混合跟它说话，你说的每一句都会以
markdown 存进你的 Obsidian。读报告时把想法说出来，Stanley 会整理成一页纸，并把**你自己的判断**
和报告原文分开。还可以让智库里的几个人物（政界、资本、学界、民间、媒体）从不同角度补充，
最后练习把它讲给老板、客户、面试官或投资人听。

语音识别、发声和记忆都在你自己的 Mac 上运行；回答来自你已经在用的 Claude Code 或 Codex。

![智库多人物讨论](docs/ui/panel.jpg)

## 安装（macOS，Apple 芯片）

```bash
git clone https://github.com/Anthony-Zou/stanley.git
cd stanley
./install.sh          # 安装依赖、语音识别模型、Ollama phonon 声音、qmd、示例人物
./install.sh --all    # 可选：更自然的中文声音（Kokoro，约 380 MB）
```

需要先装好并登录 [Claude Code](https://claude.com/claude-code)（或 Codex）。

## 使用

```bash
export STANLEY_VAULT_DIR=~/Documents/我的Vault/Stanley   # 可选，指向 Obsidian 里的一个文件夹
./up.sh ~/你的项目目录            # Claude Code
./up.sh ~/你的项目目录 codex      # Codex
./down.sh                        # 停止
```

浏览器会打开 http://localhost:7788，按住**空格**说话。

| 模式 | 作用 |
|---|---|
| **Claude Code** | 你说的话输入给编程助手，它在终端里干活，最后一句读给你听 |
| **Stanley** | 免提实时聊天，随时可以打断 |
| **智库** | 几个人物从不同立场讨论你的问题 |
| **笔记** | 只听只记。「整理今天」按主题拆分；「读完了」生成一页纸 |
| **练习** | 讲给某个角色听，被追问，最后拿到点评（语速、口头禅统计） |

![换人物、颜色和背景](docs/ui/avatars.jpg)

完整功能和配置见 [docs/GUIDE.md](docs/GUIDE.md)（英文）。

## 隐私

- 录音在本机转写，7 天后自动删除（练习模式除外）。
- 笔记是普通 markdown，存在你自己选的文件夹里；除了发给编程助手的文字，不上传任何东西。

## 许可

MIT。自带的 VRM 模型请确认它的许可允许你的用途。
