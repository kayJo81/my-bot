#!/usr/bin/env bash
# 상시 서버(Ubuntu 22.04/24.04, x86_64 또는 ARM) 준비 스크립트.
# 원격 데스크톱(x86은 크롬 원격 데스크톱, ARM은 xrdp + Xfce), 한글 글꼴, Playwright 브라우저, 네이버 로그인 아이콘을 설치합니다.
# 사용: 서버에 ubuntu 사용자로 SSH 접속해서
#   curl -fsSL https://raw.githubusercontent.com/kayJo81/my-bot/main/scripts/setup_naver_box.sh | bash
set -euo pipefail
BOT="$HOME/naverbot"
export DEBIAN_FRONTEND=noninteractive

echo "== 1/5 스왑 2GB (메모리 부족 방지) =="
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "== 2/5 데스크톱·한글 글꼴·시간대 =="
sudo apt-get update -y
sudo apt-get install -y xfce4 xfce4-terminal dbus-x11 fonts-nanum fonts-noto-cjk poppler-utils python3-venv wget git
sudo timedatectl set-timezone Asia/Seoul || true

ARCH=$(uname -m)
if [ "$ARCH" = "x86_64" ]; then
  echo "== 3/5 크롬 원격 데스크톱 =="
  if ! dpkg -s chrome-remote-desktop >/dev/null 2>&1; then
    wget -q -O /tmp/crd.deb https://dl.google.com/linux/direct/chrome-remote-desktop_current_amd64.deb
    sudo apt-get install -y /tmp/crd.deb
  fi
  echo "exec /etc/X11/Xsession /usr/bin/xfce4-session" > "$HOME/.chrome-remote-desktop-session"
else
  echo "== 3/5 원격 데스크톱(xrdp, ARM 서버용) =="
  sudo apt-get install -y xrdp
  echo "xfce4-session" > "$HOME/.xsession"
  sudo adduser xrdp ssl-cert || true
  sudo systemctl enable --now xrdp
  # 오라클 우분투 이미지는 기본 방화벽이 22번만 엽니다. 3389(원격 데스크톱)를 엽니다.
  if ! sudo iptables -C INPUT -p tcp --dport 3389 -j ACCEPT 2>/dev/null; then
    sudo iptables -I INPUT 5 -p tcp --dport 3389 -j ACCEPT
    sudo apt-get install -y netfilter-persistent iptables-persistent && sudo netfilter-persistent save || true
  fi
fi

echo "== 4/5 Playwright (게시 스크립트와 같은 버전) =="
mkdir -p "$BOT/profile"
[ -d "$BOT/venv" ] || python3 -m venv "$BOT/venv"
"$BOT/venv/bin/pip" install -q playwright==1.47.0
"$BOT/venv/bin/python" -m playwright install --with-deps chromium

echo "== 5/5 네이버 로그인 아이콘 =="
cat > "$BOT/login.py" <<'PY'
# 게시 스크립트가 쓰는 것과 같은 브라우저·프로필을 화면에 띄워 직접 로그인합니다. 로그인 후 창을 닫으면 끝.
import os
from playwright.sync_api import sync_playwright
prof = os.path.expanduser("~/naverbot/profile")
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(prof, headless=False, locale="ko-KR", timezone_id="Asia/Seoul",
                                               viewport=None, args=["--password-store=basic", "--start-maximized"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://nid.naver.com/nidlogin.login")
    page.wait_for_event("close", timeout=0)
    ctx.close()
PY
mkdir -p "$HOME/Desktop"
cat > "$HOME/Desktop/naver-login.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=네이버 로그인
Exec=$BOT/venv/bin/python $BOT/login.py
Icon=web-browser
Terminal=false
EOF
chmod +x "$HOME/Desktop/naver-login.desktop"

echo
echo "준비 완료. 다음 단계:"
if [ "$ARCH" = "x86_64" ]; then
  echo " 1) PC나 휴대폰 브라우저에서 remotedesktop.google.com/headless 로 가서 받은 명령을 이 창에 붙여 넣고 PIN을 정하세요."
  echo " 2) 크롬 원격 데스크톱으로 접속해 바탕화면의 '네이버 로그인' 아이콘으로 로그인(로그인 상태 유지 체크) 후 창을 닫으세요."
else
  echo " 1) 원격 데스크톱용 비밀번호를 정하세요:  sudo passwd ubuntu"
  echo " 2) 오라클 콘솔: 인스턴스 → 서브넷 → 보안 목록 → 수신 규칙 추가: 소스 CIDR = 내 집 IP/32, TCP 대상 포트 3389"
  echo " 3) 윈도우 '원격 데스크톱 연결'(mstsc)로 이 서버 공용 IP에 ubuntu/비밀번호로 접속 → 바탕화면 '네이버 로그인' 아이콘으로 로그인 후 창을 닫으세요."
fi
echo " 4) GitHub 저장소 Settings → Actions → Runners → New self-hosted runner(Linux, 아키텍처 $( [ "$ARCH" = x86_64 ] && echo x64 || echo ARM64 )) 명령을 이 창에 붙여 넣으세요."
echo "    config.sh 실행 때 라벨을 묻으면 naver 라고 입력하고, 끝나면: sudo ./svc.sh install && sudo ./svc.sh start"
