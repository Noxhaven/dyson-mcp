# Source from project scripts: export .env without blanking existing variables.
# Compatible with macOS bash 3.2.
load_dotenv_preserve() {
  local dotenv="${1:-.env}"
  [[ -f "$dotenv" ]] || return 0
  local line trimmed key val
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%$'\r'}"
    trimmed="${line#"${line%%[![:space:]]*}"}"
    case "$trimmed" in
      ''|\#*) continue ;;
      *=*)
        key="${trimmed%%=*}"
        val="${trimmed#*=}"
        key="${key%"${key##*[![:space:]]}"}"
        if [[ ! "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
          continue
        fi
        if [[ -z "$val" ]]; then
          continue
        fi
        if [[ -n "${!key:-}" ]]; then
          continue
        fi
        export "${key}=${val}"
        ;;
    esac
  done <"$dotenv"
}
