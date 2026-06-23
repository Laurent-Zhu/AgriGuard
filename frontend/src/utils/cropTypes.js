/**
 * 作物类型常量 —— 项目唯一数据源
 *
 * 规则：新增作物类型时只需修改此文件，
 * 地块作物选项和工人技能标签会自动同步。
 *
 * CROP_TYPES         地块可选的作物类型
 * WORKER_SKILL_TAGS  工人可选的技能标签（必须包含所有 CROP_TYPES，可多不可少）
 */

export const CROP_TYPES = ['水稻', '玉米', '棉花', '小麦', '大豆', '花生', '油菜']

// 额外技能标签：工人在作物之外还可以具备的技能
const EXTRA_SKILL_TAGS = ['蔬菜', '果树', '高粱']

export const WORKER_SKILL_TAGS = [...CROP_TYPES, ...EXTRA_SKILL_TAGS]
