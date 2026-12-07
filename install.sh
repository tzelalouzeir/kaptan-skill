#!/usr/bin/env sh
# Kaptan skill'ini Claude Code'a elle kurar (eklenti sistemi kullanılmıyorsa).
#   sh install.sh            -> ~/.claude/skills/kaptan  (tüm projelerde)
#   sh install.sh --proje    -> ./.claude/skills/kaptan  (yalnızca bu proje)
# Ayrıca ~/.local/bin/kaptan kısayolunu kurar: `kaptan kurulum`, `kaptan katalog` ...
set -eu
KAYNAK="$(cd "$(dirname "$0")" && pwd)/skills/kaptan"
if [ "${1:-}" = "--proje" ]; then HEDEF="$(pwd)/.claude/skills/kaptan"; else HEDEF="$HOME/.claude/skills/kaptan"; fi

PY=""
for aday in python3 python; do
  if command -v "$aday" >/dev/null 2>&1 && "$aday" -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then PY="$aday"; break; fi
done
[ -n "$PY" ] || { echo "Python 3.9 veya üstü gerekli: https://www.python.org/downloads/"; exit 1; }

mkdir -p "$(dirname "$HEDEF")"
rm -rf "$HEDEF"
cp -R "$KAYNAK" "$HEDEF"
echo "✔ Skill kuruldu: $HEDEF"

BIN="$HOME/.local/bin"
mkdir -p "$BIN"
cat > "$BIN/kaptan" <<KISAYOL
#!/usr/bin/env sh
exec $PY "$HEDEF/scripts/kaptan.py" "\$@"
KISAYOL
chmod +x "$BIN/kaptan"
echo "✔ Kısayol: $BIN/kaptan"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "  (PATH'te değil: kabuk ayarına ekle →  export PATH=\"\$HOME/.local/bin:\$PATH\")";; esac

echo
echo "Sıradaki adım: giriş bilgilerini gir (parola gizli sorulur):"
echo "  kaptan kurulum     # ya da: $PY \"$HEDEF/scripts/kaptan.py\" kurulum"
echo "Sonra kontrol et:"
echo "  kaptan doktor"
