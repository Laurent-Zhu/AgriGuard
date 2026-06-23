"""
YOLO model 102-class pest English→Chinese name mapping and reverse lookup.

The frontend displays Chinese names to farmers, who search by Chinese names.
However the database stores English names returned by the YOLO model.
This module provides a reverse mapping so Chinese name searches can be
translated to English names for database filtering.
"""

# English → Chinese (same as frontend PEST_NAMES)
EN_TO_ZH = {
    'rice leaf roller':                 '稻纵卷叶螟',
    'Cnaphalocrocis medinalis':         '稻纵卷叶螟',
    'rice leaf caterpillar':            '稻青虫',
    'paddy stem maggot':                '稻茎蝇',
    'asiatic rice borer':               '三化螟',
    'yellow rice borer':                '二化螟',
    'rice gall midge':                  '稻瘿蚊',
    'Rice Stemfly':                     '稻秆潜叶蝇',
    'brown plant hopper':               '褐飞虱',
    'white backed plant hopper':        '白背飞虱',
    'small brown plant hopper':         '灰飞虱',
    'rice water weevil':                '稻水象甲',
    'rice leafhopper':                  '黑尾叶蝉',
    'grain spreader thrips':            '稻蓟马',
    'rice shell pest':                  '稻壳虫',
    'grub':                             '蛴螬',
    'mole cricket':                     '蝼蛄',
    'wireworm':                         '金针虫',
    'white margined moth':              '白边地老虎',
    'black cutworm':                    '小地老虎',
    'large cutworm':                    '大地老虎',
    'yellow cutworm':                   '黄地老虎',
    'red spider':                       '红蜘蛛',
    'corn borer':                       '玉米螟',
    'army worm':                        '粘虫',
    'aphids':                           '蚜虫',
    'Potosiabre vitarsis':              '白星花金龟',
    'peach borer':                      '桃蛀螟',
    'english grain aphid':              '麦长管蚜',
    'green bug':                        '禾谷缢管蚜',
    'bird cherry-oataphid':             '麦二叉蚜',
    'wheat blossom midge':              '小麦吸浆虫',
    'penthaleus major':                 '麦叶爪螨',
    'longlegged spider mite':           '截形叶螨',
    'wheat phloeothrips':               '麦蓟马',
    'wheat sawfly':                     '小麦茎锯蜂',
    'cerodonta denticornis':            '麦秆潜叶蝇',
    'beet fly':                         '甜菜潜叶蝇',
    'flea beetle':                      '跳甲',
    'cabbage army worm':                '菜粉蝶',
    'beet army worm':                   '甜菜夜蛾',
    'Beet spot flies':                  '甜菜弄蝶',
    'meadow moth':                      '草地螟',
    'beet weevil':                      '甜菜象甲',
    'sericaorient alismots chulsky':    '东方绢金龟',
    'alfalfa weevil':                   '苜蓿象甲',
    'flax budworm':                     '亚麻蕾蛾',
    'alfalfa plant bug':                '苜蓿盲蝽',
    'tarnished plant bug':              '草地盲蝽',
    'Locustoidea':                      '蝗虫',
    'lytta polita':                     '光芫菁',
    'legume blister beetle':            '豆芫菁',
    'blister beetle':                   '芫菁',
    'therioaphis maculata Buckton':     '苜蓿斑蚜',
    'odontothrips loti':                '苜蓿蓟马',
    'Thrips':                           '蓟马',
    'alfalfa seed chalcid':             '苜蓿种子小蜂',
    'Pieris canidia':                   '东方菜粉蝶',
    'Apolygus lucorum':                 '绿盲蝽',
    'Limacodidae':                      '刺蛾',
    'Viteus vitifoliae':                '葡萄根瘤蚜',
    'Colomerus vitis':                  '葡萄瘿螨',
    'Brevipoalpus lewisi McGregor':     '葡萄短须螨',
    'oides decempunctata':              '十星叶甲',
    'Polyphagotars onemus latus':       '侧多食跗线螨',
    'Pseudococcus comstocki Kuwana':    '康氏粉蚧',
    'parathrene regalis':               '白杨透翅蛾',
    'Ampelophaga':                      '葡萄天蛾',
    'Lycorma delicatula':               '斑衣蜡蝉',
    'Xylotrechus':                      '虎天牛',
    'Cicadella viridis':                '大青叶蝉',
    'Miridae':                          '盲蝽',
    'Trialeurodes vaporariorum':        '温室白粉虱',
    'Erythroneura apicalis':            '葡萄斑叶蝉',
    'Papilio xuthus':                   '柑橘凤蝶',
    'Panonchus citri McGregor':         '柑橘全爪螨',
    'Phyllocoptes oleiverus ashmead':   '油橄榄瘿螨',
    'Icerya purchasi Maskell':          '吹绵蚧',
    'Unaspis yanonensis':               '矢尖蚧',
    'Ceroplastes rubens':               '红蜡蚧',
    'Chrysomphalus aonidum':            '褐圆蚧',
    'Parlatoria zizyphus Lucus':        '枣盾蚧',
    'Nipaecoccus vastalor':             '木瓜粉蚧',
    'Aleurocanthus spiniferus':         '橘刺粉虱',
    'Tetradacus c Bactrocera minax':    '柑橘大实蝇',
    'Dacus dorsalis(Hendel)':           '橘小实蝇',
    'Bactrocera tsuneonis':             '柑橘小实蝇',
    'Prodenia litura':                  '斜纹夜蛾',
    'Adristyrannus':                    '橘潜叶甲',
    'Phyllocnistis citrella Stainton':  '柑橘潜叶蛾',
    'Toxoptera citricidus':             '橘蚜',
    'Toxoptera aurantii':               '黑色橘蚜',
    'Aphis citricola Vander Goot':      '绣线菊蚜',
    'Scirtothrips dorsalis Hood':       '茶黄蓟马',
    'Dasineura sp':                     '梨瘿蚊',
    'Lawana imitata Melichar':          '白蛾蜡蝉',
    'Salurnis marginella Guerr':        '碧蛾蜡蝉',
    'Deporaus marginatus Pascoe':       '茶卷叶象甲',
    'Chlumetia transversa':             '荔枝尖细蛾',
    'Mango flat beak leafhopper':       '芒果扁喙叶蝉',
    'Rhytidodera bowrinii white':       '星天牛',
    'Sternochetus frigidus':            '芒果象甲',
    'Cicadellidae':                     '叶蝉',
}

# Build reverse mapping: Chinese → English (1:1)
ZH_TO_EN = {zh: en for en, zh in EN_TO_ZH.items()}

_EN_TO_ZH_NORMALIZED = {
    en.strip().lower(): zh
    for en, zh in EN_TO_ZH.items()
}


def normalize_pest_display_name(name: str | None) -> str | None:
    """
    Return the farmer-facing Chinese pest name when a known English common
    name or scientific name is provided. Unknown values are preserved.
    """
    if not name:
        return name

    normalized = name.strip()
    if not normalized:
        return normalized

    return _EN_TO_ZH_NORMALIZED.get(normalized.lower(), normalized)

# Also add common aliases that farmers might search for
# These are pest names used in the mock data / UI that don't exactly
# match any single YOLO class but should still be searchable
_ALIASES = {
    # '稻飞虱' (rice planthopper) is a colloquial umbrella term for several
    # planthopper species that ARE distinct YOLO classes. Searching this
    # should match all three.
    '稻飞虱': ['brown plant hopper', 'white backed plant hopper', 'small brown plant hopper'],
    '飞虱':   ['brown plant hopper', 'white backed plant hopper', 'small brown plant hopper'],
    # '红蜘蛛' maps directly
    '红蜘蛛':  ['red spider'],
}
# NOTE: '棉铃虫' (cotton bollworm) and '草地贪夜蛾' (fall armyworm) are NOT
# present in the 102-class YOLO model. They exist in mock/demo data as Chinese
# strings only. The search logic always ORs the original term, so these Chinese
# names still match against Chinese DB records without incorrect species aliases.



def get_english_pest_names(search_term: str):
    """
    Given a search term (possibly Chinese), return a list of English pest names
    to search for in the database.

    If the search term is already English (or can't be mapped), returns [search_term].
    """
    term = search_term.strip()
    if not term:
        return []

    # Check if term contains Chinese characters
    has_chinese = any('一' <= c <= '鿿' or '㐀' <= c <= '䶿' for c in term)

    if not has_chinese:
        # Already English — search directly
        return [term]

    # Build search terms from aliases + all Chinese names that contain the search term
    english_terms = set()

    # Check exact alias matches first
    if term in _ALIASES:
        english_terms.update(_ALIASES[term])

    # Check alias keys that contain the search term
    for alias, ens in _ALIASES.items():
        if term in alias:
            english_terms.update(ens)

    # Check all Chinese names that contain the search term
    for zh, en in ZH_TO_EN.items():
        if term in zh:
            english_terms.add(en)

    if english_terms:
        return list(english_terms)

    # No mapping found — search the term directly (might match nothing, but
    # it's the best we can do; at minimum returns an empty result set instead
    # of silently showing everything)
    return [term]
