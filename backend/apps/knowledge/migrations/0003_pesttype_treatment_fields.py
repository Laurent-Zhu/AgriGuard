from django.db import migrations, models

# 完整 102 类 YOLO 虫害名称（英文→中文）
PEST_TYPE_DATA = [
    (0,  'rice leaf roller',                   '稻纵卷叶螟'),
    (1,  'rice leaf caterpillar',               '稻青虫'),
    (2,  'paddy stem maggot',                   '稻茎蝇'),
    (3,  'asiatic rice borer',                  '三化螟'),
    (4,  'yellow rice borer',                   '二化螟'),
    (5,  'rice gall midge',                     '稻瘿蚊'),
    (6,  'Rice Stemfly',                        '稻秆潜叶蝇'),
    (7,  'brown plant hopper',                  '褐飞虱'),
    (8,  'white backed plant hopper',           '白背飞虱'),
    (9,  'small brown plant hopper',            '灰飞虱'),
    (10, 'rice water weevil',                   '稻水象甲'),
    (11, 'rice leafhopper',                     '黑尾叶蝉'),
    (12, 'grain spreader thrips',               '稻蓟马'),
    (13, 'rice shell pest',                     '稻壳虫'),
    (14, 'grub',                                '蛴螬'),
    (15, 'mole cricket',                        '蝼蛄'),
    (16, 'wireworm',                            '金针虫'),
    (17, 'white margined moth',                 '白边地老虎'),
    (18, 'black cutworm',                       '小地老虎'),
    (19, 'large cutworm',                       '大地老虎'),
    (20, 'yellow cutworm',                      '黄地老虎'),
    (21, 'red spider',                          '红蜘蛛'),
    (22, 'corn borer',                          '玉米螟'),
    (23, 'army worm',                           '粘虫'),
    (24, 'aphids',                              '蚜虫'),
    (25, 'Potosiabre vitarsis',                 '白星花金龟'),
    (26, 'peach borer',                         '桃蛀螟'),
    (27, 'english grain aphid',                 '麦长管蚜'),
    (28, 'green bug',                           '禾谷缢管蚜'),
    (29, 'bird cherry-oataphid',                '麦二叉蚜'),
    (30, 'wheat blossom midge',                 '小麦吸浆虫'),
    (31, 'penthaleus major',                    '麦叶爪螨'),
    (32, 'longlegged spider mite',              '截形叶螨'),
    (33, 'wheat phloeothrips',                  '麦蓟马'),
    (34, 'wheat sawfly',                        '小麦茎锯蜂'),
    (35, 'cerodonta denticornis',               '麦秆潜叶蝇'),
    (36, 'beet fly',                            '甜菜潜叶蝇'),
    (37, 'flea beetle',                         '跳甲'),
    (38, 'cabbage army worm',                   '菜粉蝶'),
    (39, 'beet army worm',                      '甜菜夜蛾'),
    (40, 'Beet spot flies',                     '甜菜弄蝶'),
    (41, 'meadow moth',                         '草地螟'),
    (42, 'beet weevil',                         '甜菜象甲'),
    (43, 'sericaorient alismots chulsky',       '东方绢金龟'),
    (44, 'alfalfa weevil',                      '苜蓿象甲'),
    (45, 'flax budworm',                        '亚麻蕾蛾'),
    (46, 'alfalfa plant bug',                   '苜蓿盲蝽'),
    (47, 'tarnished plant bug',                 '草地盲蝽'),
    (48, 'Locustoidea',                         '蝗虫'),
    (49, 'lytta polita',                        '光芫菁'),
    (50, 'legume blister beetle',               '豆芫菁'),
    (51, 'blister beetle',                      '芫菁'),
    (52, 'therioaphis maculata Buckton',        '苜蓿斑蚜'),
    (53, 'odontothrips loti',                   '苜蓿蓟马'),
    (54, 'Thrips',                              '蓟马'),
    (55, 'alfalfa seed chalcid',                '苜蓿种子小蜂'),
    (56, 'Pieris canidia',                      '东方菜粉蝶'),
    (57, 'Apolygus lucorum',                    '绿盲蝽'),
    (58, 'Limacodidae',                         '刺蛾'),
    (59, 'Viteus vitifoliae',                   '葡萄根瘤蚜'),
    (60, 'Colomerus vitis',                     '葡萄瘿螨'),
    (61, 'Brevipoalpus lewisi McGregor',        '葡萄短须螨'),
    (62, 'oides decempunctata',                 '十星叶甲'),
    (63, 'Polyphagotars onemus latus',          '侧多食跗线螨'),
    (64, 'Pseudococcus comstocki Kuwana',       '康氏粉蚧'),
    (65, 'parathrene regalis',                  '白杨透翅蛾'),
    (66, 'Ampelophaga',                         '葡萄天蛾'),
    (67, 'Lycorma delicatula',                  '斑衣蜡蝉'),
    (68, 'Xylotrechus',                         '虎天牛'),
    (69, 'Cicadella viridis',                   '大青叶蝉'),
    (70, 'Miridae',                             '盲蝽'),
    (71, 'Trialeurodes vaporariorum',           '温室白粉虱'),
    (72, 'Erythroneura apicalis',               '葡萄斑叶蝉'),
    (73, 'Papilio xuthus',                      '柑橘凤蝶'),
    (74, 'Panonchus citri McGregor',            '柑橘全爪螨'),
    (75, 'Phyllocoptes oleiverus ashmead',      '油橄榄瘿螨'),
    (76, 'Icerya purchasi Maskell',             '吹绵蚧'),
    (77, 'Unaspis yanonensis',                  '矢尖蚧'),
    (78, 'Ceroplastes rubens',                  '红蜡蚧'),
    (79, 'Chrysomphalus aonidum',               '褐圆蚧'),
    (80, 'Parlatoria zizyphus Lucus',           '枣盾蚧'),
    (81, 'Nipaecoccus vastalor',                '木瓜粉蚧'),
    (82, 'Aleurocanthus spiniferus',            '橘刺粉虱'),
    (83, 'Tetradacus c Bactrocera minax',       '柑橘大实蝇'),
    (84, 'Dacus dorsalis(Hendel)',              '橘小实蝇'),
    (85, 'Bactrocera tsuneonis',                '柑橘小实蝇'),
    (86, 'Prodenia litura',                     '斜纹夜蛾'),
    (87, 'Adristyrannus',                       '橘潜叶甲'),
    (88, 'Phyllocnistis citrella Stainton',     '柑橘潜叶蛾'),
    (89, 'Toxoptera citricidus',                '橘蚜'),
    (90, 'Toxoptera aurantii',                  '黑色橘蚜'),
    (91, 'Aphis citricola Vander Goot',         '绣线菊蚜'),
    (92, 'Scirtothrips dorsalis Hood',          '茶黄蓟马'),
    (93, 'Dasineura sp',                        '梨瘿蚊'),
    (94, 'Lawana imitata Melichar',             '白蛾蜡蝉'),
    (95, 'Salurnis marginella Guerr',           '碧蛾蜡蝉'),
    (96, 'Deporaus marginatus Pascoe',          '茶卷叶象甲'),
    (97, 'Chlumetia transversa',                '荔枝尖细蛾'),
    (98, 'Mango flat beak leafhopper',          '芒果扁喙叶蝉'),
    (99, 'Rhytidodera bowrinii white',          '星天牛'),
    (100, 'Sternochetus frigidus',              '芒果象甲'),
    (101, 'Cicadellidae',                       '叶蝉'),
]

# 主要 YOLO 类别的防治方案
TREATMENT_DATA = [
    {
        'pest_type': 'brown plant hopper',
        'zh_name': '褐飞虱',
        'en_name': 'brown plant hopper',
        'recommended_drug': '吡虫啉',
        'dosage': '按标签推荐剂量兑水喷雾',
        'frequency': '7-10天复查一次',
        'safety_tips': '佩戴防护用品，避开高温时段，避免污染水源',
        'source': '《水稻病虫害防治技术规程》GB/T 17980',
    },
    {
        'pest_type': 'white backed plant hopper',
        'zh_name': '白背飞虱',
        'en_name': 'white backed plant hopper',
        'recommended_drug': '噻虫嗪',
        'dosage': '25%噻虫嗪WDG 2000-3000倍液喷雾',
        'frequency': '发生初期施药，7天后复查',
        'safety_tips': '避开水稻扬花期，穿戴防护装备',
        'source': '《水稻病虫害防治技术规程》GB/T 17980',
    },
    {
        'pest_type': 'small brown plant hopper',
        'zh_name': '灰飞虱',
        'en_name': 'small brown plant hopper',
        'recommended_drug': '吡虫啉',
        'dosage': '10%吡虫啉WP 1500倍液喷雾',
        'frequency': '虫口密度达防治指标时施药',
        'safety_tips': '佩戴防护用品，远离水源和养殖区',
        'source': '《水稻病虫害防治技术规程》GB/T 17980',
    },
    {
        'pest_type': 'yellow rice borer',
        'zh_name': '二化螟',
        'en_name': 'yellow rice borer',
        'recommended_drug': '氯虫苯甲酰胺',
        'dosage': '20%氯虫苯甲酰胺SC 10ml/亩兑水30kg',
        'frequency': '卵孵化高峰期施药一次，必要时7天后补施',
        'safety_tips': '施药时远离水源，注意个人防护',
        'source': '《农药安全使用规范》NY/T 1997',
    },
    {
        'pest_type': 'asiatic rice borer',
        'zh_name': '三化螟',
        'en_name': 'asiatic rice borer',
        'recommended_drug': '三唑磷',
        'dosage': '20%三唑磷EC 100ml/亩兑水均匀喷雾',
        'frequency': '蚁螟孵化高峰前1-2天施药',
        'safety_tips': '此药对鱼类高毒，严禁污染水源',
        'source': '《水稻二化螟和三化螟防治技术》',
    },
    {
        'pest_type': 'rice leaf roller',
        'zh_name': '稻纵卷叶螟',
        'en_name': 'rice leaf roller',
        'recommended_drug': '甲维盐',
        'dosage': '5%甲维盐WDG 10-15g/亩兑水喷雾',
        'frequency': '每代初发期施药，必要时7天后复施',
        'safety_tips': '避开扬花期，施药后3天内禁止人畜入田',
        'source': '《水稻病虫害综合防治技术》',
    },
    {
        'pest_type': 'corn borer',
        'zh_name': '玉米螟',
        'en_name': 'corn borer',
        'recommended_drug': '氯虫苯甲酰胺',
        'dosage': '10ml/亩兑水30kg均匀喷雾',
        'frequency': '幼虫期施药一次，大发生时7天后补施',
        'safety_tips': '远离水源施药，戴防护手套',
        'source': '《玉米病虫害图谱》第2章',
    },
    {
        'pest_type': 'aphids',
        'zh_name': '蚜虫',
        'en_name': 'aphids',
        'recommended_drug': '啶虫脒',
        'dosage': '3%啶虫脒ME 1500-2000倍液喷雾',
        'frequency': '发生初期施药，5-7天后复查',
        'safety_tips': '蜜蜂敏感作物花期禁用，避开高温',
        'source': '《蚜虫综合防治技术手册》',
    },
    {
        'pest_type': 'army worm',
        'zh_name': '粘虫',
        'en_name': 'army worm',
        'recommended_drug': '高效氯氰菊酯',
        'dosage': '4.5%高效氯氰菊酯EC 20-30ml/亩喷雾',
        'frequency': '3龄幼虫前施药，必要时7天后补施',
        'safety_tips': '对鱼类高毒，严禁污染水体',
        'source': '《粘虫防治技术规程》',
    },
    {
        'pest_type': 'red spider',
        'zh_name': '红蜘蛛',
        'en_name': 'red spider',
        'recommended_drug': '螺螨酯',
        'dosage': '15%螺螨酯SC 3000-4000倍液均匀喷雾',
        'frequency': '螨口密度达防治指标时施药，10天后复查',
        'safety_tips': '注意轮换用药防止抗药性，避开花期',
        'source': '《果树红蜘蛛防治手册》',
    },
    {
        'pest_type': 'black cutworm',
        'zh_name': '小地老虎',
        'en_name': 'black cutworm',
        'recommended_drug': '辛硫磷',
        'dosage': '50%辛硫磷EC 500倍液灌根或毒土处理',
        'frequency': '3龄前施药，可与翻耕结合',
        'safety_tips': '土壤处理后避免儿童接触，施药后及时覆土',
        'source': '《地下害虫综合防治》',
    },
    {
        'pest_type': 'meadow moth',
        'zh_name': '草地螟',
        'en_name': 'meadow moth',
        'recommended_drug': '高效氯氰菊酯',
        'dosage': '4.5%高效氯氰菊酯EC 25ml/亩兑水均匀喷雾',
        'frequency': '幼虫3龄前施药，间隔7天视情补施',
        'safety_tips': '对鱼类有毒，避免药液流入水体',
        'source': '《草地螟防治技术规程》NY/T 1467',
    },
    {
        'pest_type': 'beet army worm',
        'zh_name': '甜菜夜蛾',
        'en_name': 'beet army worm',
        'recommended_drug': '甲维盐',
        'dosage': '5%甲维盐WDG 15g/亩兑水30kg喷雾',
        'frequency': '卵孵化盛期或幼虫初龄期施药',
        'safety_tips': '傍晚施药效果更佳，施药后24小时禁止采摘',
        'source': '《蔬菜病虫害防治图谱》',
    },
    {
        'pest_type': 'Prodenia litura',
        'zh_name': '斜纹夜蛾',
        'en_name': 'Prodenia litura',
        'recommended_drug': '氯虫苯甲酰胺',
        'dosage': '20%氯虫苯甲酰胺SC 10ml/亩兑水喷雾',
        'frequency': '3龄前傍晚施药，7天后视情补施',
        'safety_tips': '穿戴防护用品，安全间隔期7天',
        'source': '《蔬菜病虫害综合防治技术》',
    },
    {
        'pest_type': 'Thrips',
        'zh_name': '蓟马',
        'en_name': 'Thrips',
        'recommended_drug': '多杀霉素',
        'dosage': '2.5%多杀霉素SC 1000-1500倍液喷雾',
        'frequency': '发生初期用药，间隔5-7天复施',
        'safety_tips': '避开花期使用，蜜蜂敏感，注意保护天敌',
        'source': '《蓟马防治技术手册》',
    },
]


def seed_pest_types(apps, schema_editor):
    PestType = apps.get_model('knowledge', 'PestType')
    for class_id, en_name, zh_name in PEST_TYPE_DATA:
        PestType.objects.update_or_create(
            yolo_class_id=class_id,
            defaults={'en_name': en_name, 'zh_name': zh_name},
        )


def seed_treatments(apps, schema_editor):
    Treatment = apps.get_model('knowledge', 'Treatment')
    # 更新现有中文记录：补充 zh_name
    chinese_map = {
        '稻飞虱': ('brown plant hopper', '褐飞虱'),
        '棉铃虫': ('', '棉铃虫'),
        '玉米螟': ('corn borer', '玉米螟'),
        '蚜虫':   ('aphids', '蚜虫'),
        '二化螟': ('yellow rice borer', '二化螟'),
    }
    for zh, (en, zh_name) in chinese_map.items():
        Treatment.objects.filter(pest_type=zh).update(zh_name=zh_name, en_name=en)

    # 新增英文键防治记录（跳过已有同名记录）
    for row in TREATMENT_DATA:
        Treatment.objects.get_or_create(
            pest_type=row['pest_type'],
            defaults={
                'zh_name': row['zh_name'],
                'en_name': row['en_name'],
                'recommended_drug': row['recommended_drug'],
                'dosage': row['dosage'],
                'frequency': row['frequency'],
                'safety_tips': row['safety_tips'],
                'source': row['source'],
                'is_active': True,
            },
        )


def unseed_pest_types(apps, schema_editor):
    PestType = apps.get_model('knowledge', 'PestType')
    PestType.objects.all().delete()


def unseed_treatments(apps, schema_editor):
    Treatment = apps.get_model('knowledge', 'Treatment')
    Treatment.objects.filter(
        pest_type__in=[row['pest_type'] for row in TREATMENT_DATA]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('knowledge', '0002_seed_treatments'),
    ]

    operations = [
        # 1. 创建 PestType 表
        migrations.CreateModel(
            name='PestType',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ('yolo_class_id', models.IntegerField(unique=True)),
                ('en_name', models.CharField(max_length=200, unique=True)),
                ('zh_name', models.CharField(max_length=100)),
            ],
            options={'db_table': 'pest_types', 'ordering': ['yolo_class_id']},
        ),

        # 2. Treatment: 放宽现有字段约束（允许空值）
        migrations.AlterField(
            model_name='treatment',
            name='pest_type',
            field=models.CharField(db_index=True, max_length=200),
        ),
        migrations.AlterField(
            model_name='treatment',
            name='recommended_drug',
            field=models.CharField(blank=True, default='', max_length=255),
        ),
        migrations.AlterField(
            model_name='treatment',
            name='dosage',
            field=models.CharField(blank=True, default='', max_length=255),
        ),
        migrations.AlterField(
            model_name='treatment',
            name='frequency',
            field=models.CharField(blank=True, default='', max_length=255),
        ),
        migrations.AlterField(
            model_name='treatment',
            name='safety_tips',
            field=models.TextField(blank=True, default=''),
        ),
        migrations.AlterField(
            model_name='treatment',
            name='source',
            field=models.CharField(blank=True, default='', max_length=255),
        ),

        # 3. Treatment: 新增 zh_name / en_name 字段
        migrations.AddField(
            model_name='treatment',
            name='zh_name',
            field=models.CharField(blank=True, default='', max_length=100),
        ),
        migrations.AddField(
            model_name='treatment',
            name='en_name',
            field=models.CharField(blank=True, db_index=True, default='', max_length=200),
        ),

        # 4. 更新索引（en_name）
        migrations.AddIndex(
            model_name='treatment',
            index=models.Index(fields=['en_name', 'is_active'], name='treatments_en_name_is_active_idx'),
        ),

        # 5. 数据填充
        migrations.RunPython(seed_pest_types, unseed_pest_types),
        migrations.RunPython(seed_treatments, unseed_treatments),
    ]
