#!/bin/bash
# LiteSOC Linux Agent - Installation Script
# Installs the agent as a systemd service
set -e

AGENT_DIR="/opt/litesoc-agent"
CONFIG_DIR="/etc/litesoc-agent"
SERVICE_FILE="/etc/systemd/system/litesoc-agent.service"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info()  { echo -e "${GREEN}[INFO]${NC}  $1"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC}  $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

check_root() {
    if [ "$EUID" -ne 0 ]; then
        log_error "This script must be run as root (use sudo)"
        exit 1
    fi
}

check_python() {
    if command -v python3 &> /dev/null; then
        PYTHON=python3
    elif command -v python &> /dev/null; then
        PYTHON=python
    else
        log_error "Python 3 is required but not found. Please install Python 3."
        exit 1
    fi
    PY_VERSION=$($PYTHON --version 2>&1)
    log_info "Found $PY_VERSION"
}

install_deps() {
    log_info "Installing Python dependencies..."
    $PYTHON -m pip install --quiet --upgrade pip 2>/dev/null || true
    $PYTHON -m pip install --quiet -r "${SCRIPT_DIR}/requirements.txt"
    log_info "Dependencies installed"
}

copy_files() {
    log_info "Creating agent directory: ${AGENT_DIR}"
    mkdir -p "${AGENT_DIR}"

    log_info "Copying agent files..."
    for f in main.py collector.py log_monitor.py parsers.py api_client.py process_monitor.py network_monitor.py __init__.py requirements.txt; do
        if [ -f "${SCRIPT_DIR}/$f" ]; then
            cp "${SCRIPT_DIR}/$f" "${AGENT_DIR}/$f"
            log_info "  Copied $f"
        fi
    done

    log_info "Creating config directory: ${CONFIG_DIR}"
    mkdir -p "${CONFIG_DIR}"

    if [ ! -f "${CONFIG_DIR}/config.yaml" ]; then
        cp "${SCRIPT_DIR}/config.yaml" "${CONFIG_DIR}/config.yaml"
        log_info "  Installed default config"
    else
        log_info "  Config already exists, skipping"
    fi
}

create_service() {
    log_info "Creating systemd service file..."
    cat > "${SERVICE_FILE}" << EOF
[Unit]
Description=LiteSOC Linux Security Agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=${PYTHON} ${AGENT_DIR}/main.py --config ${CONFIG_DIR}/config.yaml
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal
WorkingDirectory=${AGENT_DIR}
ProtectSystem=strict
ReadWritePaths=/var/log /var/lib/litesoc-agent /tmp
NoNewPrivileges=false

[Install]
WantedBy=multi-user.target
EOF

    systemctl daemon-reload
    log_info "Service file created"
}

enable_and_start() {
    log_info "Enabling service..."
    systemctl enable litesoc-agent.service

    log_info "Starting service..."
    systemctl start litesoc-agent.service

    sleep 2
    if systemctl is-active --quiet litesoc-agent.service; then
        log_info "Service is running"
    else
        log_warn "Service may not have started. Check: journalctl -u litesoc-agent -n 20"
    fi
}

print_status() {
    echo ""
    echo "======================================"
    echo "  LiteSOC Agent Installation Complete"
    echo "======================================"
    echo ""
    echo "  Agent files:   ${AGENT_DIR}"
    echo "  Config file:   ${CONFIG_DIR}/config.yaml"
    echo "  Service file:  ${SERVICE_FILE}"
    echo ""
    echo "  Commands:"
    echo "    Status:  systemctl status litesoc-agent"
    echo "    Logs:    journalctl -u litesoc-agent -f"
    echo "    Stop:    systemctl stop litesoc-agent"
    echo "    Restart: systemctl restart litesoc-agent"
    echo ""
    echo "  Edit config:  sudo nano ${CONFIG_DIR}/config.yaml"
    echo ""
}

main() {
    echo "LiteSOC Linux Agent Installer"
    echo "=============================="
    echo ""

    check_root
    check_python
    install_deps
    copy_files
    create_service
    enable_and_start
    print_status
}

main "$@"
