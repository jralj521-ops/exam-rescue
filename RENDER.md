# Render 上线步骤（5 分钟，手机也能做）

仓库里已经齐了：`Dockerfile`、`render.yaml`（已配好 Disk 和健康检查）、`DEPLOY.md`。

## 1. 建 GitHub 仓库
1. 打开 github.com，用 jralj521@gmail.com 登录（没有账号先注册一个）
2. New repository → 名字填 `exam-rescue` → Public → Create
3. 点 `uploading an existing file`，把这个文件夹里的全部文件拖进去 → Commit

## 2. 在 Render 上部署
1. 打开 render.com，用同一个 Gmail 登录
2. New → Web Service → Build and deploy from a Git repository → 选 `exam-rescue`
3. Render 会读到 `render.yaml`，自动填好：Docker 环境、免费实例、Disk（`/app/data`，1GB）、Health Check（`/api/health`）
4. 点 Create Web Service，等几分钟，拿到 `https://exam-rescue-xxxx.onrender.com`

## 3. 上线后必做的自检
- 打开 `https://你的链接/api/health`，看到 `{"ok": true, ...}` 就成了
- 在首页贴一段资料生成一份计划，确认能出放弃清单
- 把 `/p/xxxx` 分享链接发给一个同学，让他点开确认能看
- 演示当天提前打开一次首页，把免费实例唤醒（免费版会休眠）

详细说明见 `DEPLOY.md` 方案 B。
