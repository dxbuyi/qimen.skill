# 奇门遁甲 Skill

基于 Claude Code 的奇门遁甲排盘与预测分析工具。采用查表法快速排盘，无需长时间推算。

## 功能

- **快速排盘** — 预置18局地盘速查表，直接查表排盘
- **四盘齐排** — 天盘（九星）、地盘（三奇六仪）、人盘（八门）、神盘（八神）
- **格局判断** — 吉格凶格速查，伏吟反吟空亡入墓等特殊状态
- **综合断局** — 五步断局法，针对事业、财运、婚姻、疾病等给出分析

## 安装

```bash
# 全局安装（所有项目可用）
git clone https://github.com/你的用户名/qimen-skill ~/.claude/skills/qimen

# 或项目级安装
mkdir -p .claude/skills
git clone https://github.com/你的用户名/qimen-skill .claude/skills/qimen
```

## 使用

在 Claude Code 中输入关键词触发：

`奇门遁甲` `奇门` `遁甲` `排奇门` `奇门排盘` `奇门预测` `qimen`

## 文件结构

```
qimen-skill/
├── SKILL.md                    # 主入口（排盘流程指令）
├── references/
│   ├── dipan-lookup.md         # ★ 18局地盘速查表（核心）
│   ├── lookup-tables.md        # ★ 九星八门八神速查表
│   ├── jieqi-lookup.md         # 节气定局速查
│   └── duanju-quick.md         # 断局速查（用神、格局、象意）
├── LICENSE
└── README.md
```

## 声明

奇门遁甲作为中国传统文化遗产，本 Skill 仅供学习研究和娱乐参考。

## License

MIT
