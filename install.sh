#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTALL_DIR="$HOME/.local/bin"
ZSHRC="$HOME/.zshrc"
PATH_LINE='export PATH="$HOME/.local/bin:$PATH"'

mkdir -p "$INSTALL_DIR"
cat > "$INSTALL_DIR/jmsn" <<EOF
#!/bin/bash
exec python3 "$SCRIPT_DIR/jmsn.py" "\$@"
EOF
chmod +x "$INSTALL_DIR/jmsn"

if ! grep -Fq "$PATH_LINE" "$ZSHRC" 2>/dev/null; then
  printf '\n# JMSN command-line assistant\n%s\n' "$PATH_LINE" >> "$ZSHRC"
fi

echo
echo "JMSN Version 1.3 installed."
echo
echo "Run:"
echo "  source ~/.zshrc"
echo "  jmsn status"
