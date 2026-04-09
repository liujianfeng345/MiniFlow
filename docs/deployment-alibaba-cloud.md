# MiniFlow 阿里云部署指南

> 本文档详细说明如何将 MiniFlow AI Agent 系统部署到阿里云 ECS 服务器，包含从零开始的完整流程。

## 部署架构

```
用户访问 -> 阿里云 SLB/安全组 -> Nginx（SSL 终止）-> Docker Compose 集群
                                     |
                              [MiniFlow 服务]
                              - 后端 (FastAPI): 8000 端口
                              - 前端 (Streamlit): 8501 端口  
                              - ChromaDB: 8000 端口（内部）
```

## 一、准备工作

### 1.1 服务器资源

| 资源 | 规格要求 | 说明 |
|------|---------|------|
| ECS 实例 | 2核4G 或更高 | 建议 Ubuntu 22.04 LTS |
| 系统盘 | 40GB+ | 用于系统、Docker 和项目文件 |
| 安全组 | 开放端口 | 80, 443, 22, 8001, 8501 |
| 域名 | 可选 | 用于 HTTPS 访问 |
| 公网 IP | 必需 | 服务器访问地址 |

### 1.2 阿里云控制台操作

1. **创建 ECS 实例**
   - 地域选择：根据用户所在地选择最近区域（如 `华东1（杭州）`）
   - 实例规格：`ecs.c7.large` (2vCPU 4GiB) 或更高
   - 镜像：`Ubuntu 22.04 LTS 64位`
   - 系统盘：`40GB ESSD云盘`
   - 公网 IP：勾选分配公网 IPv4

2. **配置安全组**
   ```
   入方向规则：
   - 端口: 22, 协议: TCP, 源: 0.0.0.0/0 (SSH)
   - 端口: 80, 协议: TCP, 源: 0.0.0.0/0 (HTTP)
   - 端口: 443, 协议: TCP, 源: 0.0.0.0/0 (HTTPS)
   - 端口: 8001, 协议: TCP, 源: 0.0.0.0/0 (API 调试)
   - 端口: 8501, 协议: TCP, 源: 0.0.0.0/0 (前端调试)
   ```

3. **绑定弹性公网 IP（如需要）**
   - 如实例未分配公网IP，可购买弹性公网IP并绑定

4. **域名解析（可选但推荐）**
   - 在阿里云域名控制台添加 A 记录：
     ```
     记录类型: A
     主机记录: @ 或 miniflow (子域名)
     记录值: 服务器公网 IP
     TTL: 10分钟
     ```

## 二、服务器初始化

通过 SSH 连接服务器：

```bash
ssh root@your-server-ip
# 或使用密钥：ssh -i your-key.pem root@your-server-ip
```

### 2.1 系统更新与基础工具

```bash
# 更新系统
apt update && apt upgrade -y

# 安装基础工具
apt install -y curl wget git vim htop net-tools ufw

# 设置时区
timedatectl set-timezone Asia/Shanghai

# 安装 Docker 官方版本
curl -fsSL https://get.docker.com | sh

# 安装 Docker Compose v2
mkdir -p /usr/local/lib/docker/cli-plugins
curl -SL https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64 \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
chmod +x /usr/local/lib/docker/cli-plugins/docker-compose

# 验证安装
docker --version
docker compose version

# 启动 Docker 并设置开机自启
systemctl start docker
systemctl enable docker
```

### 2.2 配置非 root 用户（可选但推荐）

```bash
# 创建部署用户
adduser deployer
usermod -aG sudo deployer
usermod -aG docker deployer

# 切换到部署用户
su - deployer

# 配置 SSH 密钥（可选）
mkdir -p ~/.ssh
chmod 700 ~/.ssh
# 将本地公钥复制到 authorized_keys
```

### 2.3 防火墙配置

```bash
# 启用防火墙（如果使用 ufw）
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
# 可选：允许调试端口
ufw allow 8001/tcp
ufw allow 8501/tcp
ufw --force enable
```

## 三、部署 MiniFlow

### 3.1 克隆项目代码

```bash
# 切换到用户主目录
cd ~

# 克隆项目（使用你的仓库地址）
git clone https://github.com/your-username/MiniFlow.git
cd MiniFlow

# 或者从现有项目打包上传
# scp -r /local/path/MiniFlow root@server-ip:/home/deployer/
```

### 3.2 配置环境变量

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 文件，设置 API 密钥
vim .env
```

`.env` 文件内容示例：

```bash
# LLM API 密钥
DEEPSEEK_API_KEY=your-deepseek-api-key-here
OPENAI_API_KEY=your-openai-api-key-here
ANTHROPIC_API_KEY=your-anthropic-api-key-here

# 搜索 API 密钥
TAVILY_API_KEY=your-tavily-api-key-here

# 认证令牌（生产环境建议启用）
API_TOKEN=your-secure-api-token-here

# 其他配置
LOG_LEVEL=INFO
```

### 3.3 配置文件检查

确保 `config.yaml` 存在且配置正确：

```bash
# 检查 config.yaml
cat config.yaml | head -30

# 关键配置项：
# 1. llm.provider - 选择默认 LLM 提供商
# 2. sandbox.mode - 生产环境建议使用 "local"
# 3. memory.enabled - 确保为 true
# 4. tools.bash.allowed_commands - 根据需求调整白名单
```

### 3.4 构建并启动服务

#### 方案 A：使用生产 Docker Compose（推荐）

```bash
# 设置环境变量（或在 .env 文件中配置）
export DEEPSEEK_API_KEY="your-api-key"
export OPENAI_API_KEY="your-openai-api-key"
export TAVILY_API_KEY="your-tavily-api-key"
export API_TOKEN="your-secure-token"

# 使用生产配置启动
docker compose -f docker-compose.prod.yml up --build -d

# 查看日志
docker compose -f docker-compose.prod.yml logs -f

# 查看服务状态
docker compose -f docker-compose.prod.yml ps
```

#### 方案 B：自定义部署

如果需要更精细的控制，可以创建自定义 `docker-compose` 文件：

```yaml
# docker-compose.custom.yml
version: '3.8'

services:
  chromadb:
    image: chromadb/chroma:0.5.21
    container_name: miniflow-chromadb
    restart: always
    volumes:
      - chroma_data:/chroma/chroma
    environment:
      - IS_PERSISTENT=TRUE
      - PERSIST_DIRECTORY=/chroma/chroma
      - ANONYMIZED_TELEMETRY=FALSE
    networks:
      - miniflow-network

  backend:
    build: .
    container_name: miniflow-backend
    restart: always
    environment:
      - DEEPSEEK_API_KEY=${DEEPSEEK_API_KEY}
      - TAVILY_API_KEY=${TAVILY_API_KEY}
      - API_TOKEN=${API_TOKEN}
      - CHROMADB_HOST=chromadb
      - CHROMADB_PORT=8000
      - PYTHONUNBUFFERED=1
    volumes:
      - workspace_data:/app/workspace
      - ./skills:/app/skills:ro
      - ./config.yaml:/app/config.yaml:ro
    depends_on:
      - chromadb
    networks:
      - miniflow-network
    command: uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --workers 4

  frontend:
    build:
      context: .
      dockerfile: Dockerfile.frontend
    container_name: miniflow-frontend
    restart: always
    environment:
      - API_BASE_URL=http://backend:8000
      - STREAMLIT_SERVER_PORT=8501
      - STREAMLIT_SERVER_ADDRESS=0.0.0.0
    depends_on:
      - backend
    networks:
      - miniflow-network

volumes:
  chroma_data:
  workspace_data:

networks:
  miniflow-network:
    driver: bridge
```

启动自定义配置：

```bash
docker compose -f docker-compose.custom.yml up -d
```

### 3.5 验证服务运行

```bash
# 检查容器状态
docker ps

# 检查后端健康
curl http://localhost:8001/docs
# 或使用公网 IP
curl http://your-server-ip:8001/docs

# 检查前端访问
curl -I http://localhost:8501

# 查看服务日志
docker logs miniflow-backend
docker logs miniflow-frontend
```

## 四、配置 HTTPS 与反向代理

### 4.1 安装 Nginx

```bash
apt install -y nginx certbot python3-certbot-nginx
```

### 4.2 配置 Nginx 反向代理

创建配置文件 `/etc/nginx/sites-available/miniflow`：

```nginx
upstream backend {
    server localhost:8001;
}

upstream frontend {
    server localhost:8501;
}

server {
    listen 80;
    server_name your-domain.com;  # 替换为你的域名
    server_tokens off;

    # 前端静态文件缓存（Streamlit 自带服务，这里主要做代理）
    location / {
        proxy_pass http://frontend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }

    # API 后端
    location /api/ {
        proxy_pass http://backend/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # 其他后端端点
    location ~ ^/(docs|openapi|chat|upload|skills|memory) {
        proxy_pass http://backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

启用站点配置：

```bash
ln -s /etc/nginx/sites-available/miniflow /etc/nginx/sites-enabled/
nginx -t  # 测试配置
systemctl restart nginx
```

### 4.3 获取 SSL 证书

```bash
# 使用 Certbot 获取 Let's Encrypt 证书
certbot --nginx -d your-domain.com -d www.your-domain.com

# 证书会自动续期，可以测试续期
certbot renew --dry-run
```

### 4.4 配置自动重定向 HTTP -> HTTPS

Certbot 会自动修改 Nginx 配置，强制 HTTPS。如需手动配置：

```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}
```

## 五、生产环境优化

### 5.1 资源限制与监控

修改 `docker-compose.prod.yml` 添加资源限制：

```yaml
services:
  backend:
    # ... 其他配置 ...
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 2G
        reservations:
          cpus: '0.5'
          memory: 512M
```

### 5.2 日志管理

配置日志轮转，创建 `/etc/docker/daemon.json`：

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

重启 Docker：`systemctl restart docker`

### 5.3 数据备份

创建备份脚本 `/home/deployer/backup.sh`：

```bash
#!/bin/bash
BACKUP_DIR="/home/deployer/backups"
DATE=$(date +%Y%m%d_%H%M%S)

mkdir -p $BACKUP_DIR

# 备份 Docker 卷数据
docker run --rm -v miniflow_chroma_data_prod:/data -v $BACKUP_DIR:/backup alpine \
    tar czf /backup/chromadb_$DATE.tar.gz -C /data .

docker run --rm -v miniflow_workspace_prod:/data -v $BACKUP_DIR:/backup alpine \
    tar czf /backup/workspace_$DATE.tar.gz -C /data .

# 备份配置文件
tar czf $BACKUP_DIR/config_$DATE.tar.gz /home/deployer/MiniFlow/config.yaml /home/deployer/MiniFlow/.env

# 清理旧备份（保留最近7天）
find $BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete

echo "Backup completed: $BACKUP_DIR/*_$DATE.tar.gz"
```

设置定时任务：

```bash
crontab -e
# 添加：0 2 * * * /home/deployer/backup.sh
```

### 5.4 监控与告警

安装监控工具：

```bash
# 安装 Prometheus Node Exporter
docker run -d \
  --name node-exporter \
  --restart always \
  --pid host \
  --network host \
  -v "/:/host:ro,rslave" \
  prom/node-exporter:latest \
  --path.rootfs=/host

# 访问监控：http://your-server-ip:9100/metrics
```

## 六、域名访问与安全加固

### 6.1 配置域名访问

1. **更新前端环境变量**：
   修改 `frontend/app.py` 中的 API 地址，或通过 Docker 环境变量设置：
   ```bash
   # 在 docker-compose 中设置
   environment:
     - API_BASE_URL=https://your-domain.com/api
   ```

2. **配置 CORS**：
   确保后端允许你的域名，检查 `backend/app/main.py` 中的 CORS 配置。

### 6.2 安全加固措施

```bash
# 1. 更新 API 令牌
export API_TOKEN=$(openssl rand -hex 32)
echo "API_TOKEN=$API_TOKEN" >> .env

# 2. 禁用调试端口（生产环境）
ufw deny 8001/tcp
ufw deny 8501/tcp

# 3. 配置 SSH 密钥登录，禁用密码
vim /etc/ssh/sshd_config
# 设置：PasswordAuthentication no
systemctl restart sshd

# 4. 设置 fail2ban 防止暴力破解
apt install -y fail2ban
systemctl enable fail2ban
systemctl start fail2ban
```

## 七、故障排查

### 7.1 常见问题

#### 问题1：容器启动失败
```bash
# 查看详细日志
docker logs miniflow-backend --tail 50

# 常见原因：
# 1. API 密钥未设置：检查 .env 文件
# 2. 端口冲突：netstat -tulpn | grep :8000
# 3. 内存不足：free -h
```

#### 问题2：前端无法连接后端
```bash
# 检查网络连通性
docker exec miniflow-frontend curl -v http://backend:8000/docs

# 检查 CORS 配置
curl -H "Origin: https://your-domain.com" -v https://your-domain.com/docs
```

#### 问题3：记忆存储失败
```bash
# 检查 ChromaDB 连接
docker exec miniflow-backend curl http://chromadb:8000/api/v1/heartbeat

# 检查数据卷权限
docker volume inspect miniflow_chroma_data_prod
```

### 7.2 调试命令集

```bash
# 查看所有容器状态
docker ps -a

# 查看资源使用
docker stats

# 进入容器调试
docker exec -it miniflow-backend bash

# 检查服务依赖
docker compose -f docker-compose.prod.yml exec backend curl http://chromadb:8000

# 查看实时日志
docker compose -f docker-compose.prod.yml logs -f --tail 50

# 重启单个服务
docker compose -f docker-compose.prod.yml restart backend
```

## 八、更新与维护

### 8.1 应用更新流程

```bash
cd /home/deployer/MiniFlow

# 拉取最新代码
git pull origin main

# 重建并重启服务
docker compose -f docker-compose.prod.yml down
docker compose -f docker-compose.prod.yml up --build -d

# 清理旧镜像
docker image prune -f
```

### 8.2 监控命令

```bash
# 健康检查脚本
#!/bin/bash
API_STATUS=$(curl -s -o /dev/null -w "%{http_code}" https://your-domain.com/docs)
FRONTEND_STATUS=$(curl -s -o /dev/null -w "%{http_code}" https://your-domain.com)

if [ "$API_STATUS" != "200" ] || [ "$FRONTEND_STATUS" != "200" ]; then
    echo "服务异常！" | mail -s "MiniFlow 监控告警" admin@example.com
fi
```

## 九、成本估算

| 资源 | 规格 | 月费用（估算） |
|------|------|---------------|
| ECS 实例 | ecs.c7.large (2vCPU 4GiB) | ¥150-200 |
| 云盘 | 40GB ESSD | ¥20-30 |
| 公网带宽 | 按量付费 1-5Mbps | ¥50-100 |
| 域名 | .com 域名 | ¥60/年 |
| SSL 证书 | Let's Encrypt (免费) | ¥0 |
| **总计** | | **¥220-330/月** |

**节省建议**：
1. 使用抢占式实例（约60%折扣）
2. 选择按量付费，根据使用情况调整
3. 使用阿里云优惠券和新用户折扣

## 十、附录

### 10.1 阿里云控制台快捷链接

- [ECS 控制台](https://ecs.console.aliyun.com/)
- [安全组配置](https://ecs.console.aliyun.com/#/securityGroup)
- [域名控制台](https://dc.console.aliyun.com/)
- [监控控制台](https://cloudmonitor.console.aliyun.com/)

### 10.2 参考文档

1. [阿里云 ECS 文档](https://help.aliyun.com/product/25365.html)
2. [Docker 官方文档](https://docs.docker.com/)
3. [Nginx 配置指南](https://nginx.org/en/docs/)
4. [Certbot 使用指南](https://certbot.eff.org/instructions)

### 10.3 紧急联系方式

- 阿里云工单：控制台 → 工单管理
- 技术支持：400-801-3266
- 社区支持：[阿里云社区](https://developer.aliyun.com/)

---

**部署完成标志**：
- ✅ 域名 https://your-domain.com 可访问前端
- ✅ API 文档 https://your-domain.com/docs 可访问
- ✅ 文件上传功能正常
- ✅ AI 对话和工具调用正常
- ✅ 记忆存储功能正常

**最后更新**: 2026-04-09  
**文档版本**: v1.0