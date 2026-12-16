#!/bin/bash
# Bundle three.js (MIT) + the GLTF loader + avatar3d.src.js into one classic script: web/static/vendor/avatar3d.js (loaded with the page's nonce).
# Needs Node 18+; `npm install` runs in a temporary folder, nothing is added to the project.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d)"
cp "$HERE/avatar3d.src.js" "$TMP/"
cd "$TMP"
npm init -y >/dev/null 2>&1
npm install --silent three@0.170.0 esbuild@0.24.0
mkdir -p "$HERE/../../../web/static/vendor"
npx esbuild avatar3d.src.js --bundle --minify --format=iife --target=es2020 --legal-comments=none \
  --banner:js="/* avatar3d: three.js r170 (MIT, https://threejs.org) + GLTFLoader + Avatar3D glue (tools/avatars/web/avatar3d.src.js) */" \
  --outfile="$HERE/../../../web/static/vendor/avatar3d.js"
cp node_modules/three/LICENSE "$HERE/../../../web/static/vendor/THREE-LICENSE.txt"
ls -la "$HERE/../../../web/static/vendor"
