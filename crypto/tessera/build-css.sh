#!/bin/sh
# Regenerate src/static/app.css: Tailwind CSS utilities + the Basecoat UI
# component system, tree-shaken to the classes used in the templates. The
# compiled stylesheet is committed, so this is only needed after changing the
# markup. Requires bun (https://bun.sh). Uses a throwaway temp dir, so the
# challenge keeps no Node project (no package.json, lockfile, or node_modules).
set -eu
here="$(CDPATH= cd "$(dirname "$0")" && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

bun add --cwd "$tmp" -d \
  tailwindcss@4.3.5 @tailwindcss/cli@4.3.5 basecoat-css@1.3.0 >/dev/null

cat > "$tmp/input.css" <<EOF
@import "tailwindcss" source(none);
@import "basecoat-css";
@source "$here/src/templates/**/*.html";
@source "$here/src/static/*.js";
EOF

(cd "$tmp" && bunx tailwindcss -i input.css -o "$here/src/static/app.css" --minify)
echo "wrote $here/src/static/app.css"
