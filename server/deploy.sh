#!/usr/bin/env bash
# 按图索骥 后端部署脚本（Ubuntu 22.04）
#
# 用法：把整个 Fupan 目录上传到服务器后，执行：
#   bash server/deploy.sh
#
# 可用环境变量覆盖：
#   APP_ROOT=/opt/antu  PORT=8102
set -euo pipefail

APP_ROOT="${APP_ROOT:-/opt/antu}"
APP_DIR="$APP_ROOT/server"
PORT="${PORT:-8102}"
SERVICE="antu"
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_ROOT="$(dirname "$SOURCE_DIR")"

echo "==> 准备目录 $APP_ROOT"
sudo mkdir -p "$APP_ROOT"
sudo chown "$USER":"$USER" "$APP_ROOT"
rsync -a --exclude data --exclude venv --exclude .env --exclude __pycache__ "$SOURCE_DIR"/ "$APP_DIR"/
if [ -d "$SOURCE_ROOT/web" ]; then
  rsync -a "$SOURCE_ROOT/web"/ "$APP_ROOT/web"/
  echo "    网页端已同步到 $APP_ROOT/web"
fi

echo "==> 创建虚拟环境并安装依赖"
if [ ! -d "$APP_DIR/venv" ]; then
  python3 -m venv "$APP_DIR/venv"
fi
"$APP_DIR/venv/bin/pip" install -q -i https://pypi.tuna.tsinghua.edu.cn/simple --upgrade pip
"$APP_DIR/venv/bin/pip" install -q -i https://pypi.tuna.tsinghua.edu.cn/simple -r "$APP_DIR/requirements.txt"

echo "==> 初始化环境变量"
if [ ! -f "$APP_DIR/.env" ]; then
  cat > "$APP_DIR/.env" <<'EOF'
# hy3，OpenAI 兼容接口
LLM_BASE_URL=https://tokenhub.tencentmaas.com/v1
LLM_API_KEY=
LLM_MODEL=hy3
LLM_MAX_TOKENS=8192
EOF
  chmod 600 "$APP_DIR/.env"
  echo "    已生成 $APP_DIR/.env，请填入 LLM_API_KEY 后执行：sudo systemctl restart $SERVICE"
fi

echo "==> 注册 systemd 服务"
sudo tee "/etc/systemd/system/$SERVICE.service" >/dev/null <<EOF
[Unit]
Description=Antu Reproduction Backend
After=network.target

[Service]
User=$USER
WorkingDirectory=$APP_DIR
EnvironmentFile=$APP_DIR/.env
ExecStart=$APP_DIR/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port $PORT
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now "$SERVICE"
sudo systemctl restart "$SERVICE"

sleep 3
echo "==> 健康检查"
if curl -sf "http://127.0.0.1:$PORT/api/health"; then
  echo ""
  echo "部署完成：后端监听 127.0.0.1:$PORT"
else
  echo "健康检查失败，查看日志：journalctl -u $SERVICE -n 80 --no-pager"
  exit 1
fi
