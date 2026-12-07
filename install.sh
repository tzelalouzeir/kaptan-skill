#!/usr/bin/env sh
# Kaptan skill'ini Claude Code'a elle kurar (eklenti sistemi kullanılmıyorsa).
#   sh install.sh            -> ~/.claude/skills/kaptan  (tüm projelerde)
#   sh install.sh --proje    -> ./.claude/skills/kaptan  (yalnızca bu proje)
set -eu
KAYNAK="$(cd "$(dirname "$0")" && pwd)/skills/kaptan"
if [ "${1:-}" = "--proje" ]; then HEDEF="$(pwd)/.claude/skills/kaptan"; else HEDEF="$HOME/.claude/skills/kaptan"; fi

command -v python3 >/dev/null 2>&1 || { echo "python3 gerekli (3.9+)"; exit 1; }
mkdir -p "$(dirname "$HEDEF")"
rm -rf "$HEDEF"
cp -R "$KAYNAK" "$HEDEF"
echo "Skill kuruldu: $HEDEF"

AYAR="$HOME/.config/kaptan/kaptan.env"
if [ ! -f "$AYAR" ]; then
  mkdir -p "$(dirname "$AYAR")"; chmod 700 "$(dirname "$AYAR")"
  cat > "$AYAR" <<'AYARLAR'
# Gao Kaptan giriş bilgileri. Bu dosyayı kimseyle paylaşma, git'e koyma.
KAPTAN_USERNAME=
KAPTAN_PASSWORD=
# Yalnızca LLM için: Panel -> LLM Servisi -> Anahtarlar
KAPTAN_API_KEY=
# İsteğe bağlı varsayılanlar
KAPTAN_PROJE=
KAPTAN_POD=
AYARLAR
  chmod 600 "$AYAR"
  echo "Ayar şablonu oluşturuldu: $AYAR  -> kullanıcı adı ve parolanı yaz."
else
  echo "Ayar dosyası zaten var: $AYAR"
fi
echo "Dene: python3 \"$HEDEF/scripts/kaptan.py\" giris && python3 \"$HEDEF/scripts/kaptan.py\" katalog"
