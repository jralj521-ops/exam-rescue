# 部署手册

三种部署方式，按你的条件选一种。目标都是同一个：**一个别人点开就能用的 HTTPS 链接**。

---

## 先确认一件事

这个应用是**单进程 + SQLite**，所有数据存在容器里的 `/app/data/app.db`。
它不需要数据库服务器、不需要 Node、不需要构建步骤。

这意味着：**只要有台能装 Docker 的机器，10 分钟就能上线**。
也意味着：**别开多个副本**。SQLite 是单文件，多副本会互相覆盖。一台机器一个实例就够，几十上百个用户完全不虚。

---

## 方案 A：自己的 VPS（推荐，最可控）

一台 1 核 1G 的机器足够，Ubuntu 22.04 或 24.04。

**① 装 Docker（一次性）**

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER   # 重新登录后生效，之后不用加 sudo
```

**② 把项目传上去**

```bash
# 在本地
scp exam-rescue.zip user@<你的服务器IP>:~/
# 在服务器上
ssh user@<你的服务器IP>
unzip exam-rescue.zip && cd exam-rescue
```

**③ 先跑起来看看**

```bash
docker compose up -d --build
curl http://localhost:8000/api/health
```

看到 `{"ok": true, ...}` 就成了。这时 `http://<服务器IP>:8000` 已经能打开。

**④ 绑域名 + 自动 HTTPS**

域名 A 记录指向服务器 IP，等 DNS 生效，然后：

```bash
DOMAIN=exam.你的域名.com docker compose -f docker-compose.yml -f compose.https.yml up -d
```

Caddy 会自动申请证书、自动续期。几十秒后 `https://exam.你的域名.com` 就能用。
这一步同时把 8000 端口的对外暴露收掉了，只有 Caddy 能进来。

**⑤ 记得开防火墙**

```bash
sudo ufw allow 22,80,443/tcp
sudo ufw enable
```

---

## 方案 B：Render（不想碰服务器）

Render 能直接识别 Dockerfile，推 GitHub 就行。

1. 把 `exam-rescue/` 推到 GitHub
2. Render → New → Web Service → 选这个仓库 → Runtime 自动识别为 Docker
3. **关键**：在 Disks 里加一个 Disk，Mount Path 填 `/app/data`，大小 1GB
   —— 不加的话每次重启数据全丢，你的用户数统计会归零
4. Health Check Path 填 `/api/health`
5. 部署完拿到 `https://xxx.onrender.com`

注意：免费实例会休眠，**演示当天一定要提前访问一次把它唤醒**，别在评委面前等三十秒冷启动。
真要提交，建议上最低配的付费实例。

---

## 方案 C：Railway

同理，识别 Dockerfile 自动构建。区别是 Railway 用 Volume 而不是 Disk：

```bash
railway init
railway volume add --mount-path /app/data
railway up
```

`PORT` 由平台注入，应用已经支持，不用改代码。

---

## 上线后必做的四项自检

```bash
# 1. 服务活着
curl -s https://你的域名/api/health

# 2. 真的能生成计划（别只看首页）
curl -s -X POST https://你的域名/api/plan \
  -H 'Content-Type: application/json' \
  -d '{"course":"测试","exam_at":"2026-12-15T09:00","hours_per_day":2,"level":"once","source":"第一章 测试内容，这一章讲的是基本概念的定义和分类方法，需要掌握其原理与适用条件，以及三个典型应用场景的区别与联系，考试中常以简答题形式出现。"}'

# 3. 用手机流量打开首页（不是连 WiFi），确认没被墙、没证书问题
# 4. 生成一份计划，把 /p/xxxx 链接发给一个同学，让他点开
```

第 4 步最重要——**分享链接打不开，你的增长引擎就是坏的**。

---

## 数据怎么看、怎么备份

```bash
# 进容器看统计
docker compose exec app python3 -c "
import sqlite3
c = sqlite3.connect('/app/data/app.db')
for row in c.execute('SELECT name, COUNT(*) FROM events GROUP BY name'):
    print(row)
"

# 把数据库拷出来（提交材料要用到的用户数据在这里）
docker compose cp app:/app/data/app.db ./app.db
```

这些数字就是你提交时要拿出来的证据：`plan_created` 多少人建了计划、
`answer` 多少人真的做了题、`view` 分享链接被点开多少次。

---

## 常见坑

**容器起来就退出，日志报 `unable to open database file`**
数据目录权限不对。用 `docker-compose.yml` 里的命名卷方案就不会有这个问题；
如果你改成了 `./data:/app/data` 绑定挂载，宿主机上要先 `mkdir -p data && sudo chown 1000:1000 data`。

**改了代码但页面没变**
`docker compose up -d --build` 少了 `--build`。

**HTTPS 一直申请不下来**
域名没解析到这台机器，或者 80 端口被占。先 `curl -I http://你的域名` 看能不能通。

**想接大模型**
把 `docker-compose.yml` 里 `OPENAI_API_KEY` 那三行取消注释，填 Key，`docker compose up -d`。
不填也完全能用，会自动走本地引擎。

---

## 演示前 10 分钟清单

- [ ] 提前打开一次首页，把服务唤醒
- [ ] 准备一段 200 字左右的演示资料，存在备忘录里，现场直接粘贴
- [ ] 提前生成一份计划，把 `/p/xxxx` 链接复制到剪贴板
- [ ] 手机开好数据流量，确认链接能打开
- [ ] 数据面板截图存本地，万一网络挂了直接翻图片