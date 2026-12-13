import subprocess
import platform

IS_WINDOWS = platform.system() == "Windows"

DIAGNOSTIC_TOOLS = [
    {
        "name": "run_diagnostic",
        "description": (
            "Run a read-only shell command for diagnostics (status checks, log queries, "
            "resource inspection). Do NOT use for write or destructive operations."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to run. Read-only diagnostics only."
                }
            },
            "required": ["command"]
        }
    },
    {
        "name": "check_service",
        "description": "Check the status of a running service (e.g. nginx, postgresql, redis).",
        "input_schema": {
            "type": "object",
            "properties": {
                "service": {
                    "type": "string",
                    "description": "Service name"
                }
            },
            "required": ["service"]
        }
    },
    {
        "name": "get_logs",
        "description": "Fetch recent log lines for a service or a log file path.",
        "input_schema": {
            "type": "object",
            "properties": {
                "target": {
                    "type": "string",
                    "description": "Service name (e.g. 'nginx') or absolute log file path"
                },
                "lines": {
                    "type": "integer",
                    "description": "Number of recent lines to fetch. Default 50.",
                    "default": 50
                }
            },
            "required": ["target"]
        }
    },
    {
        "name": "check_resources",
        "description": "Check system resource usage: disk, memory, cpu, processes, or network.",
        "input_schema": {
            "type": "object",
            "properties": {
                "resource": {
                    "type": "string",
                    "enum": ["disk", "memory", "cpu", "processes", "network"],
                    "description": "Which resource to inspect"
                }
            },
            "required": ["resource"]
        }
    }
]

_BLOCKED_PATTERNS = [
    "rm -rf", "rmdir /s", "mkfs", "dd if=", "> /dev",
    "chmod 777 /", "sudo su", ":(){:|:&};:"
]

def _safe_run(command: str, timeout: int = 10) -> str:
    lower = command.lower()
    for pat in _BLOCKED_PATTERNS:
        if pat in lower:
            return f"BLOCKED: command matches destructive pattern '{pat}'"
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True,
            text=True, timeout=timeout
        )
        output = (result.stdout or result.stderr or "(no output)").strip()
        return output[:3000]  # cap output size
    except subprocess.TimeoutExpired:
        return f"TIMEOUT: command exceeded {timeout}s"
    except Exception as e:
        return f"ERROR: {e}"


def run_diagnostic(command: str) -> str:
    return _safe_run(command)


def check_service(service: str) -> str:
    if IS_WINDOWS:
        return _safe_run(f"sc query {service}")
    return _safe_run(f"systemctl status {service} --no-pager -l")


def get_logs(target: str, lines: int = 50) -> str:
    if target.startswith("/") or target.startswith("C:\\"):
        cmd = f"Get-Content -Tail {lines} \"{target}\"" if IS_WINDOWS else f"tail -n {lines} {target}"
    else:
        cmd = f"Get-EventLog -LogName Application -Source {target} -Newest {lines}" \
              if IS_WINDOWS else f"journalctl -u {target} -n {lines} --no-pager"
    return _safe_run(cmd)


def check_resources(resource: str) -> str:
    if IS_WINDOWS:
        cmds = {
            "disk":      "wmic logicaldisk get caption,size,freespace",
            "memory":    "wmic OS get TotalVisibleMemorySize,FreePhysicalMemory",
            "cpu":       "wmic cpu get loadpercentage",
            "processes": "tasklist /fo table",
            "network":   "netstat -an | findstr LISTENING",
        }
    else:
        cmds = {
            "disk":      "df -h",
            "memory":    "free -m",
            "cpu":       "uptime && cat /proc/loadavg",
            "processes": "ps aux --sort=-%cpu | head -20",
            "network":   "ss -tlnp",
        }
    return _safe_run(cmds.get(resource, f"echo 'unknown resource: {resource}'"))


def execute_tool(name: str, inputs: dict) -> str:
    if name == "run_diagnostic":
        return run_diagnostic(inputs["command"])
    if name == "check_service":
        return check_service(inputs["service"])
    if name == "get_logs":
        return get_logs(inputs["target"], inputs.get("lines", 50))
    if name == "check_resources":
        return check_resources(inputs["resource"])
    return f"ERROR: unknown tool '{name}'"
