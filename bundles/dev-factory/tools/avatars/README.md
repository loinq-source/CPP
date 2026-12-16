# Realistic 3D people (Blender + MPFB)

The team room shows every member as a realistic 3D person: a MakeHuman body (MPFB) with skin, eyes, teeth, brows, lashes, hair and clothes, a full
skeleton (163 bones, skin weights), face morph targets (blink, jaw, smile, brows) and 18 body animation clips. They are built here, exported as GLB to
`web/static/models/<member id>.glb` and drawn in the page by three.js (`web/static/vendor/avatar3d.js`).

Everything in `web/static/models` and `web/static/vendor` is **already built and shipped**: you only need this folder to change a character or an animation.

## Rebuild the characters
1. Blender 4.2 or newer (tested with 4.5 LTS): <https://www.blender.org/download/>
2. The MPFB extension: `Blender --background --command extension install-file -r user_default --enable mpfb2.zip`
   (zip from <https://files.makehumancommunity.org/plugins/>, GPL-3.0-or-later; the add-on itself is not redistributed here).
3. The MakeHuman asset packs (all CC0): `makehuman_system_assets`, `skins01`, `skins02`, `shirts01`, `pants01`, `shoes01`, `suits01`, `skirts01`, `dress01` and the
   functional packs `faceunits01`, `visemes02` from <https://static.makehumancommunity.org/assets/assetpacks.html>. Unzip each into the MPFB user data folder
   (`~/Library/Application Support/Blender/4.5/extensions/.user/user_default/mpfb/data` on macOS).
4. `Blender --background --python tools/avatars/build_avatars.py -- [member id ...]` (about 90 seconds per person).

* `cast.py` is the look of each member (macro sliders, skin, hair, clothes). Change it and rebuild.
* `clips.py` and `anim_lib.py` are the animations: procedural, keyed with 2-bone IK for legs and arms, no motion capture and no downloaded animation.
  The walk cycle has the same stride as the page moves the person, so the stance foot does not slide.
* `preview.py` renders a Blender preview; `web/build.sh` rebuilds `vendor/avatar3d.js` (three.js r170 + GLTFLoader, MIT).

## Licences and credits
* MakeHuman system assets, skins, clothes, shoes and the face unit targets used here: **CC0** (public domain). MPFB (code): GPL-3.0-or-later; characters exported with it are not covered by it.
* three.js: MIT (`web/static/vendor/THREE-LICENSE.txt`).
* Not used: Mixamo, Ready Player Me, any asset with an attribution or non-commercial condition.
