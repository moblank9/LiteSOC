#!/bin/bash
# LiteSOC Linux Agent - Uninstallation Script
# Stops and removes the agent service, files, and configuration
set -e

AGENT_DIR="/opt/litesoc-agent"
CONFIG_DIR="/etc/litesoc-agent"
SERVICE_FILE="/etc/systemd/system/litesoc-agent.service"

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

stop_service() {
    if systemctl is-active --quiet litesoc-agent.service 2>/dev/null; then
        log_info "Stopping service..."
        systemctl stop litesoc-agent.service
    fi

    if systemctl is-enabled --quiet litesoc-agent.service 2>/dev/null; then
        log_info "Disabling service..."
        systemctl disable litesoc-agent.service
    fi
}

remove_service() {
    if [ -f "${SERVICE_FILE}" ]; then
        log_info "Removing service file..."
        rm -f "${SERVICE_FILE}"
        systemctl daemon-reload
    fi
}

remove_files() {
    if [ -d "${AGENT_DIR}" ]; then
        log_info "Removing agent directory: ${AGENT_DIR}"
        rm -rf "${AGENT_DIR}"
    fi

    if [ -d "${CONFIG_DIR}" ]; then
        log_warn "Removing config directory: ${CONFIG_DIR}"
        rm -rf "${CONFIG_DIR}"
    fi

    ID_FILE="/var/lib/litesoc-agent/agent_id"
    if [ -f "${ID_FILE}" ]; then
        rm -f "${ID_FILE}"
    fi
    if [ -d "/var/lib/litesoc-agent" ]; then
        rmdir /var/lib/litesoc-agent 2>/dev/null || true
    fi
}

main() {
    echo "LiteSOC Linux Agent Uninstaller"
    echo "================================="
    echo ""

    check_root
    stop_service
    remove_service
    remove_files

    echo ""
    echo -e "${GREEN}LiteSOC Agent has been uninstalled.${NC}"
    echo ""
}

main "$@"
