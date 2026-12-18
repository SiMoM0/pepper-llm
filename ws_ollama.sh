#!/usr/bin/env bash
# Start/stop the PRIVATE Ollama server on the shared workstation (localhost only) and the SSH tunnel.
# Usage: ./ws_ollama.sh start|stop|status
set -euo pipefail
cd "$(dirname "$0")"  # tunnel pid/log files live next to this script
WS="${PEPPER_WS:-pepper@147.162.98.98}"
PORT=11500
SSH=(ssh -o BatchMode=yes -o ConnectTimeout=10)
TUNNEL_PID=.tunnel.pid

case "${1:-}" in
start)
  "${SSH[@]}" "$WS" "set -e; cd ~/pepper-llm
    test -f ollama.pid && ps -p \$(cat ollama.pid) >/dev/null && { echo 'server già attivo'; exit 0; }
    echo 'GPU prima:'; nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu --format=csv,noheader
    nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader
    ss -tln | grep -q ':$PORT ' && { echo 'porta $PORT occupata da altro, mi fermo'; exit 1; }
    used=\$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
    [ \"\$used\" -gt ${GPU_MAX_USED_MIB:-6000} ] && { echo \"GPU già occupata da altri (\$used MiB usati): non avvio\"; exit 1; }
    OLLAMA_HOST=127.0.0.1:$PORT OLLAMA_MODELS=\$HOME/pepper-llm/models OLLAMA_KEEP_ALIVE=5m \
    OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_CONTEXT_LENGTH=8192 \
    setsid nohup ollama/bin/ollama serve >> logs/ollama.log 2>&1 < /dev/null &
    echo \$! > ollama.pid; sleep 3; echo \"server PID \$(cat ollama.pid)\""
  if [ -f "$TUNNEL_PID" ] && kill -0 "$(cat "$TUNNEL_PID")" 2>/dev/null; then echo "tunnel già attivo"; else
    "${SSH[@]}" -N -o ExitOnForwardFailure=yes -L "$PORT:127.0.0.1:$PORT" "$WS" >tunnel.log 2>&1 </dev/null &
    echo $! > "$TUNNEL_PID"; sleep 2
    kill -0 "$(cat "$TUNNEL_PID")" 2>/dev/null || { echo "tunnel fallito:"; cat tunnel.log; rm -f "$TUNNEL_PID"; exit 1; }
    echo "tunnel PID $(cat "$TUNNEL_PID") -> http://127.0.0.1:$PORT"
  fi ;;
stop)
  [ -f "$TUNNEL_PID" ] && { kill "$(cat "$TUNNEL_PID")" 2>/dev/null || true; rm -f "$TUNNEL_PID"; echo "tunnel fermato"; }
  # kills only the PID this script recorded
  "${SSH[@]}" "$WS" 'cd ~/pepper-llm; test -f ollama.pid || { echo "server non attivo"; exit 0; }
    kill $(cat ollama.pid) 2>/dev/null; sleep 2; rm -f ollama.pid; echo "server fermato"
    nvidia-smi --query-gpu=memory.used --format=csv,noheader' ;;
status)
  "${SSH[@]}" "$WS" 'cd ~/pepper-llm; test -f ollama.pid && ps -o pid,etime,cmd -p $(cat ollama.pid) || echo "server non attivo"
    nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader'
  [ -f "$TUNNEL_PID" ] && kill -0 "$(cat "$TUNNEL_PID")" 2>/dev/null && echo "tunnel attivo" || echo "tunnel non attivo" ;;
*) echo "uso: $0 start|stop|status"; exit 1 ;;
esac
