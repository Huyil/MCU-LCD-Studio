#!/bin/bash
# 通用静态站点发布脚本（不包含任何服务器地址/密钥）
#
# 用法:
#   DEPLOY_HOST=your-host.example \
#   DEPLOY_PATH=/var/www/lcd \
#   DEPLOY_URL=https://your-host.example/lcd/ \
#   bash deploy-server.sh
#
# 可选:
#   DEPLOY_USER=deploy       SSH 用户（默认 root）
#   DEPLOY_KEY=~/.ssh/id_rsa SSH 私钥
#   DEPLOY_PORT=2233         SSH 端口（默认 22；非标准端口的服务器必须设）
#   DEPLOY_BASE=/lcd/        Vite base，默认 /lcd/
#   DEPLOY_CLOUD_KEY=...     在线存档写密钥（PUT/DELETE 的 X-LCD-Key）。不设置则不注入,
#                            公开构建里保存/删除会被服务器 403 拒绝 (读取不受影响)。
set -e
cd "$(dirname "$0")"

: "${DEPLOY_HOST:?请设置 DEPLOY_HOST（目标服务器）}"
: "${DEPLOY_PATH:?请设置 DEPLOY_PATH（站点目录）}"
DEPLOY_USER="${DEPLOY_USER:-root}"
DEPLOY_PORT="${DEPLOY_PORT:-}"
DEPLOY_BASE="${DEPLOY_BASE:-/lcd/}"

echo "== 构建 =="
node_modules/.bin/vite build --base="$DEPLOY_BASE"

# 私有部署: 把写密钥注入 index.html 的 window.__LCD_CLOUD_KEY__。
# 不能写进源码/仓库 (公开仓库不带密钥); 每次构建后注入一次, 密钥只出现在发布产物里。
if [ -n "${DEPLOY_CLOUD_KEY:-}" ]; then
  case "$DEPLOY_CLOUD_KEY" in
    *[\&\#/|]*)
      echo "DEPLOY_CLOUD_KEY 含 sed 特殊字符 (& # / |), 请换一个只含字母/数字/-/_ 的密钥" >&2
      exit 1
      ;;
  esac
  echo "== 注入在线存档写密钥 (X-LCD-Key) =="
  sed -i "s#<head>#<head><script>window.__LCD_CLOUD_KEY__='${DEPLOY_CLOUD_KEY}';</script>#" dist/index.html
fi

echo "== 上传 dist/ =="
RSYNC_SSH="ssh -o BatchMode=yes"
if [ -n "${DEPLOY_PORT:-}" ]; then
  RSYNC_SSH="$RSYNC_SSH -p $DEPLOY_PORT"
fi
if [ -n "${DEPLOY_KEY:-}" ]; then
  RSYNC_SSH="$RSYNC_SSH -i $DEPLOY_KEY"
fi
# 服务器没装 rsync (常见于精简系统) 时退回 tar over ssh:
# 先完整解到 <目录>.new, 再原子换名, 等价于 rsync --delete 且不会发布到一半留下半个站点.
if command -v rsync >/dev/null 2>&1 && $RSYNC_SSH "$DEPLOY_USER@$DEPLOY_HOST" 'command -v rsync >/dev/null 2>&1'; then
  rsync -az --delete -e "$RSYNC_SSH" dist/ "$DEPLOY_USER@$DEPLOY_HOST:$DEPLOY_PATH"
else
  echo "远端没有 rsync → 改用 tar over ssh (临时目录 + 原子替换)"
  $RSYNC_SSH "$DEPLOY_USER@$DEPLOY_HOST" "rm -rf '$DEPLOY_PATH.new' && mkdir -p '$DEPLOY_PATH.new'"
  tar czf - -C dist . | $RSYNC_SSH "$DEPLOY_USER@$DEPLOY_HOST" "tar xzf - -C '$DEPLOY_PATH.new'"
  $RSYNC_SSH "$DEPLOY_USER@$DEPLOY_HOST" "set -e
    if [ -e '$DEPLOY_PATH' ]; then
      chown -R --reference='$DEPLOY_PATH' '$DEPLOY_PATH.new' 2>/dev/null || true
      mv '$DEPLOY_PATH' '$DEPLOY_PATH.old-'\$(date +%Y%m%d-%H%M%S)
    fi
    mv '$DEPLOY_PATH.new' '$DEPLOY_PATH'"
fi

if [ -n "${DEPLOY_URL:-}" ]; then
  echo "== 验证 =="
  WANT=$(grep -o 'index-[A-Za-z0-9_-]*\.js' dist/index.html | head -1)
  GOT=$(curl -s --max-time 8 "$DEPLOY_URL" | grep -o 'index-[A-Za-z0-9_-]*\.js' | head -1 || true)
  if [ -n "$WANT" ] && [ "$WANT" = "$GOT" ]; then
    echo "bundle: $GOT ✓"
  else
    echo "bundle: 服务器 ${GOT:-无} ≠ 本地 ${WANT:-无}"
  fi
  echo "HTTP: $(curl -s -o /dev/null -w '%{http_code}' --max-time 8 "$DEPLOY_URL" || true)"
fi
