"""The wardrobe of the two base people (Man and Woman): the catalogue of 3D pieces and the body morph keys.

Everything here is the single source of truth for `build_avatars.py` (what to build) and, through `web/static/models/wardrobe.json`, for the page and the server
(what can be chosen, in which colours, in three languages). Assets are CC0 MakeHuman packs (clothes, shoes, hair, hats); the "shell" pieces are made here in Blender
from the body itself (so they follow every body change for free): see shells.py.
"""

# ---- the body: one morph key per slider of the Agent studio ------------------------------------------------------------------------
# key name -> [(MakeHuman target name, weight)]. The page drives a key between -1 and +1 (a negative weight mirrors the target), see `gain` and the slider range in
# `SLIDERS`. "build+" and "build-" are two separate keys because heavier and lighter bodies do not mirror each other.
B = "body"          # applies to the body and to every piece of clothing
H = "head"          # applies to the head parts only (face, eyes, brows, lashes, teeth) and to hair and hats

KEYS = {
    "shoulders": (B, [("measure-shoulder-dist-incr", 1.0)]),
    "bust": (B, [("measure-bust-circ-incr", 1.0)]),
    "waist": (B, [("measure-waist-circ-incr", 1.0)]),
    "hips": (B, [("measure-hips-circ-incr", 1.0), ("buttocks-volume-incr", .5)]),
    "arms": (B, [("measure-upperarm-circ-incr", 1.0), ("l-lowerarm-fat-incr", .5), ("r-lowerarm-fat-incr", .5)]),
    "thighs": (B, [("measure-thigh-circ-incr", 1.0)]),
    "calves": (B, [("measure-calf-circ-incr", 1.0)]),
    "legs": (B, [("upperlegs-height-incr", 1.0), ("lowerlegs-height-incr", 1.0)]),
    "feet": (B, [("l-foot-scale-incr", 1.0), ("r-foot-scale-incr", 1.0)]),
    "neck": (B, [("measure-neck-circ-incr", 1.0)]),
    "build+": (B, [("measure-waist-circ-incr", .9), ("measure-hips-circ-incr", .7), ("stomach-pregnant-incr", .55), ("l-upperleg-fat-incr", .8), ("r-upperleg-fat-incr", .8),
                   ("l-upperarm-fat-incr", .8), ("r-upperarm-fat-incr", .8), ("l-lowerleg-fat-incr", .5), ("r-lowerleg-fat-incr", .5), ("torso-scale-horiz-incr", .35),
                   ("buttocks-volume-incr", .6), ("measure-neck-circ-incr", .4)]),
    "build-": (B, [("measure-waist-circ-decr", .9), ("measure-hips-circ-decr", .7), ("l-upperleg-fat-decr", .8), ("r-upperleg-fat-decr", .8), ("l-upperarm-fat-decr", .8),
                   ("r-upperarm-fat-decr", .8), ("l-lowerleg-fat-decr", .5), ("r-lowerleg-fat-decr", .5), ("torso-scale-horiz-decr", .35), ("measure-neck-circ-decr", .4)]),
    "face": (H, [("head-scale-horiz-incr", 1.0)]),
    "jaw": (H, [("chin-width-incr", 1.0), ("l-cheek-volume-incr", .4), ("r-cheek-volume-incr", .4)]),
    "eyes": (H, [("l-eye-scale-incr", 1.0), ("r-eye-scale-incr", 1.0)]),
    "brows": (H, [("eyebrows-trans-up", 1.0)]),
    "nose": (H, [("nose-scale-horiz-incr", .7), ("nose-scale-vert-incr", .5), ("nose-volume-incr", .5)]),
    "lips": (H, [("mouth-lowerlip-volume-incr", 1.0), ("mouth-upperlip-height-incr", .6)]),
}
# Studio slider (the names the page and agents.json use) -> morph key(s), the slider's range around 1.0 and how strongly the key moves per unit.
# weight = (v - 1) / (hi - 1) for v >= 1 and -(1 - v) / (1 - lo) for v < 1, times `gain`. "build" (0.75..1.4) picks build- or build+.
SLIDERS = {
    "shoulders": ("shoulders", .85, 1.2, 1.0), "bust": ("bust", .6, 1.5, 1.0), "waist": ("waist", .8, 1.2, 1.0), "hips": ("hips", .85, 1.25, 1.0), "arms": ("arms", .8, 1.3, 1.0),
    "thighs": ("thighs", .85, 1.3, 1.0), "calves": ("calves", .85, 1.2, 1.0), "legs": ("legs", .9, 1.1, 1.0), "feet": ("feet", .85, 1.2, 1.0), "neck": ("neck", .85, 1.25, 1.0),
    "face": ("face", .9, 1.12, 1.0), "jaw": ("jaw", .85, 1.2, 1.0), "eyes": ("eyes", .8, 1.3, 1.0), "brows": ("brows", .7, 1.5, 1.0), "nose": ("nose", .8, 1.3, 1.0), "lips": ("lips", .7, 1.5, 1.0),
}

# ---- the pieces ---------------------------------------------------------------------------------------------------------------------
# slot: top | outer | dress (one piece: dresses and full outfits) | bottom | socks | shoe | acc | hat | hair | beard | glasses
# src: the MakeHuman asset name, or {"male": ..., "female": ...}; ("shell", name) = made from the body in shells.py; None = nothing is drawn.
# colours: the swatches offered in the studio (the first one is the default); the piece is tinted with the chosen colour.
# keys: B (body keys) or H (head keys), what the piece follows when the body changes. names: en / vi / ja.
def N(en, vi, ja):
    return {"en": en, "vi": vi, "ja": ja}


C_TOP = ["#f8fafc", "#ef4444", "#f97316", "#facc15", "#22c55e", "#14b8a6", "#38bdf8", "#3b82f6", "#8b5cf6", "#ec4899", "#94a3b8", "#1f2937"]
C_DARK = ["#1f2937", "#2f3a4f", "#3d3a36", "#4a4036", "#64748b", "#1e3a8a", "#065f46", "#7f1d1d", "#d6c7a1", "#f1f5f9"]
C_SHOE = ["#111827", "#f8fafc", "#78350f", "#b91c1c", "#1d4ed8", "#64748b"]
C_HAT = ["#111827", "#334155", "#b91c1c", "#1d4ed8", "#15803d", "#f59e0b", "#f8fafc"]
C_SOCK = ["#f8fafc", "#111827", "#64748b", "#b91c1c", "#1d4ed8", "#facc15"]
C_ACC = ["#b91c1c", "#111827", "#1d4ed8", "#15803d", "#f59e0b", "#f8fafc", "#7c3aed"]
C_SHIRT = ["#f8fafc", "#dbeafe", "#bfdbfe", "#e0f2fe", "#fce7f3", "#e5e7eb", "#fef3c7", "#bbf7d0"]
C_OUT = ["#1f2937", "#334155", "#78350f", "#1e3a8a", "#065f46", "#7f1d1d", "#d6c7a1", "#f1f5f9"]
C_FROCK = ["#be185d", "#7c3aed", "#0ea5e9", "#16a34a", "#f59e0b", "#ef4444", "#111827", "#f8fafc"]
C_FRAME = ["#111827", "#78350f", "#b91c1c", "#1d4ed8", "#d4af37", "#94a3b8"]

ITEMS = [
    # -- tops
    dict(id="shirt", slot="top", src=("shell", "shirt-long"), names=N("Dress shirt (long sleeve)", "Áo sơ mi dài tay", "ワイシャツ（長袖）"), colours=C_SHIRT),
    dict(id="shirtshort", slot="top", src=("shell", "shirt-short"), names=N("Dress shirt (short sleeve)", "Áo sơ mi ngắn tay", "ワイシャツ（半袖）"), colours=C_SHIRT),
    dict(id="blouse", slot="top", src=("shell", "shirt-3q"), names=N("Blouse (3/4 sleeve)", "Áo kiểu tay lỡ", "ブラウス（七分袖）"), colours=C_SHIRT),
    dict(id="polo", slot="top", src="namuhekam_male_polo_shirt", names=N("Polo shirt", "Áo polo", "ポロシャツ"), colours=C_TOP),
    # -- jackets (worn over the top)
    dict(id="jacket", slot="outer", src=("shell", "jacket"), names=N("Jacket", "Áo khoác", "ジャケット"), colours=C_OUT),
    dict(id="shortvest", slot="outer", src=("shell", "outervest"), names=N("Vest", "Áo khoác gi-lê", "アウターベスト"), colours=C_OUT),
    # -- dresses and full outfits (they replace the top and the bottom)
    dict(id="suit2", slot="dress", src="male_casualsuit03", names=N("Casual outfit 2", "Bộ đồ thường 2", "カジュアル2"), colours=C_OUT),
    dict(id="suit4", slot="dress", src="male_casualsuit05", names=N("Casual outfit 4", "Bộ đồ thường 4", "カジュアル4"), colours=C_OUT),
    dict(id="suitf1", slot="dress", src="toigo_female_suit", names=N("Suit with skirt", "Bộ vest nữ 1", "スーツ（レディース1）"), colours=C_OUT),
    dict(id="suitf2", slot="dress", src="toigo_female_suit_2", names=N("Suit 2", "Bộ vest nữ 2", "スーツ（レディース2）"), colours=C_OUT),
    dict(id="suitm3", slot="dress", src="toigo_male_suit_3", names=N("Suit 3", "Bộ vest nam 3", "スーツ（メンズ3）"), colours=C_OUT),
    dict(id="suitm4", slot="dress", src="toigo_male_suit_tie_and_jacket", names=N("Suit with tie", "Bộ vest cà vạt", "ネクタイ付きスーツ"), colours=C_OUT),
    dict(id="suitbow", slot="dress", src="toigo_suit_with_jacket_and_bowtie", names=N("Suit with bow tie", "Bộ vest nơ", "蝶ネクタイのスーツ"), colours=C_OUT),
    dict(id="blazer", slot="dress", src=dict(male="toigo_male_double-breasted_suit", female="toigo_female_double-breasted_suit"), names=N("Double-breasted suit", "Vest hai hàng khuy", "ダブルスーツ"), colours=C_OUT),
    dict(id="elegant", slot="dress", src=dict(male="male_elegantsuit01", female="female_elegantsuit01"), names=N("Elegant suit", "Bộ vest lịch sự", "エレガントスーツ"), colours=C_OUT),
    dict(id="dinner", slot="dress", src="toigo_suit_with_dinner_jacket", names=N("Dinner suit", "Bộ vest dạ tiệc", "ディナースーツ"), colours=C_OUT),
    # -- bottoms
    dict(id="pants", slot="bottom", src="toigo_wool_pants", names=N("Trousers", "Quần dài", "長ズボン"), colours=C_DARK),
    dict(id="slacks", slot="bottom", src=("shell", "slacks"), names=N("Slim trousers", "Quần tây ôm", "スリムパンツ"), colours=C_DARK),
    dict(id="skirt", slot="bottom", src="toigo_skirt_with_lace_ruffle", names=N("Ruffle skirt", "Chân váy xếp ly", "フリルスカート"), colours=C_DARK),
    dict(id="longskirt", slot="bottom", src="toigo_long_full_skirt", names=N("Long skirt", "Chân váy dài", "ロングスカート"), colours=C_DARK),
    # -- socks (made from the legs, so they follow them)
    dict(id="ankle", slot="socks", src=("shell", "sock-ankle"), names=N("Ankle socks", "Tất cổ ngắn", "アンクルソックス"), colours=C_SOCK),
    dict(id="crew", slot="socks", src=("shell", "sock-crew"), names=N("Crew socks", "Tất cổ vừa", "クルーソックス"), colours=C_SOCK),
    dict(id="tights", slot="socks", src=("shell", "tights"), names=N("Tights", "Quần tất", "タイツ"), colours=C_SOCK),
    # -- shoes
    dict(id="loafer", slot="shoe", src="shoes01", names=N("Leather shoes", "Giày da", "革靴"), colours=C_SHOE),
    dict(id="lowtop", slot="shoe", src="shoes06", names=N("Low-top shoes", "Giày vải", "ローカットシューズ"), colours=C_SHOE),
    dict(id="ankleboot", slot="shoe", src=dict(male="toigo_ankle_boots_male", female="toigo_ankle_boots_female"), names=N("Ankle boots", "Bốt cổ chân", "アンクルブーツ"), colours=C_SHOE),
    dict(id="oxford", slot="shoe", src="shoes02", names=N("Oxford shoes", "Giày tây", "オックスフォード"), colours=C_SHOE),
    dict(id="flats2", slot="shoe", src="toigo_flats", names=N("Flats", "Giày bệt", "フラットシューズ"), colours=C_SHOE),
    dict(id="bowflat", slot="shoe", src="toigo_ballet_flats_with_bows", names=N("Flats with bow", "Giày bệt nơ", "リボン付きフラット"), colours=C_SHOE),
    dict(id="flat", slot="shoe", src="toigo_ballet_flats", names=N("Ballet flats", "Giày búp bê", "バレエシューズ"), colours=C_SHOE),
    # -- accessories (made from the body) and headwear
    dict(id="scarf", slot="acc", src=("shell", "scarf"), names=N("Scarf", "Khăn quàng", "スカーフ"), colours=C_ACC),
    dict(id="tie", slot="acc", src=("shell", "tie"), names=N("Tie", "Cà vạt", "ネクタイ"), colours=C_ACC),
    dict(id="belt", slot="acc", src=("shell", "belt"), names=N("Belt", "Thắt lưng", "ベルト"), colours=C_ACC),
    dict(id="fedora", slot="hat", src="fedora01", keys=H, names=N("Fedora", "Mũ phớt", "フェドーラ"), colours=C_HAT),
    # -- hair (the MakeHuman styles plus a buzz cut made from the scalp)
    dict(id="short1", slot="hair", src="short01", keys=H, names=N("Short 1", "Ngắn 1", "ショート1")),
    dict(id="short2", slot="hair", src="short02", keys=H, names=N("Short 2", "Ngắn 2", "ショート2")),
    dict(id="short3", slot="hair", src="short03", keys=H, names=N("Short 3", "Ngắn 3", "ショート3")),
    dict(id="short4", slot="hair", src="short04", keys=H, names=N("Short 4", "Ngắn 4", "ショート4")),
    dict(id="afro", slot="hair", src="afro01", keys=H, names=N("Afro", "Xù", "アフロ")),
    dict(id="bob", slot="hair", src="bob01", keys=H, names=N("Side-swept bob", "Bob rẽ lệch", "サイドボブ")),
    dict(id="bob2", slot="hair", src="bob02", keys=H, names=N("Bob", "Tóc bob", "ボブ")),
    dict(id="braid", slot="hair", src="braid01", keys=H, names=N("Braid", "Tết", "三つ編み")),
    dict(id="long", slot="hair", src="long01", keys=H, names=N("Long", "Dài", "ロング")),
    dict(id="pony", slot="hair", src="ponytail01", keys=H, names=N("Ponytail", "Đuôi ngựa", "ポニーテール")),
    dict(id="buzz", slot="hair", src=("shell", "buzz"), keys=H, names=N("Buzz cut", "Cạo sát", "坊主")),
    # -- face extras
    dict(id="stubble", slot="beard", src=("shell", "stubble"), keys=H, names=N("Stubble", "Râu ria", "無精ひげ"), colours=None),
    dict(id="full", slot="beard", src=("shell", "beard"), keys=H, names=N("Full beard", "Râu đầy", "あごひげ"), colours=None),
    dict(id="round", slot="glasses", src=("shell", "glasses-round"), keys=H, names=N("Round glasses", "Kính tròn", "丸メガネ"), colours=C_FRAME),
    dict(id="square", slot="glasses", src=("shell", "glasses-square"), keys=H, names=N("Square glasses", "Kính vuông", "四角メガネ"), colours=C_FRAME),
    dict(id="shades", slot="glasses", src=("shell", "glasses-shades"), keys=H, names=N("Sunglasses", "Kính râm", "サングラス"), colours=C_FRAME),
]

SLOT_NAMES = {"top": "top", "outer": "outer", "dress": "dress", "bottom": "bottom", "socks": "socks", "shoe": "shoe", "acc": "acc", "hat": "hat", "hair": "hair_style", "beard": "beard", "glasses": "glasses"}

# What an Agent of the first Agent studio (drawn figure) saved -> the nearest piece now. Used by the server and the page, so no saved Agent loses its look.
LEGACY = {
    "top": dict(tank="shirtshort", camisole="shirt", crop="shirt", tube="shirt", tee="shirtshort", vtee="shirtshort", crew="shirtshort", polo="polo", long="shirt", shirt="shirt", blouse="shirt", sweater="shirt",
                turtle="shirt", hoodie="shirt", sweat="shirt", suit="shirt", bodice="shirt", vest="shirt"),
    "outer": dict(cardigan="jacket", vest="shortvest", denim="jacket", blazer="jacket", bomber="jacket", coat="jacket", jacket="jacket", shortvest="shortvest"),
    "dress": dict(sundress="none", bodycon="none", aline="none", maxi="none", pinafore="none", shift="none", halter="none", midi="none", fluted="none", fullskirt="none", cutout="none", strapless="none",
                  kimono="none", flapper="none", suit1="suit2", suit3="suit4", worksuit="none", fcasual="none", fcasual2="none", sport="none"),
    "bottom": dict(jeans="pants", slim="pants", chinos="pants", cargo="pants", wide="pants", jogger="pants", leggings="pants", shorts="pants", bermuda="pants", capri="pants", mini="skirt", miniskirt="skirt",
                   midi="skirt", tiered="skirt", harem="pants", longskirt="longskirt", long="pants"),
    "socks": dict(ankle="ankle", crew="crew", knee="crew", tights="tights"),
    "shoe": dict(sneaker="loafer", hightop="lowtop", loafer="loafer", oxford="loafer", boot="ankleboot", ankleboot="ankleboot", heel="ankleboot", flat="flat", sandal="flat", flip="flat", slipper="flat",
                 trainer="lowtop", runner="lowtop", tallboot="ankleboot", overknee="ankleboot", stiletto="ankleboot"),
    "acc": dict(scarf="scarf", tie="tie", belt="belt"),
    "hair_style": dict(short="short1", buzz="buzz", side="short2", pixie="short3", bob="bob2", long="long", wavy="long", pony="pony", twin="pony", bun="pony", braid="braid", curly="afro", afro="afro",
                       mohawk="buzz", bald="none", crew="short4", quiff="short1", undercut="short2", slick="short4", manbun="pony", longm="bob", lob="bob", bangs="long", highpony="pony", halfup="long",
                       messybun="pony"),
    "hat": dict(cap="none", beanie="none", fedora2="fedora"),
}
