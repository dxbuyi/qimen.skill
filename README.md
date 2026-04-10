# 奇门遁甲 Skill

基于 Claude Code 的奇门遁甲排盘与预测分析工具。通过交互式对话收集起局信息，排出完整的时家奇门转盘，参照传统奇门遁甲典籍进行综合断局分析。

## 功能

- **信息收集** — 逐步收集起局时间、所问事项等信息
- **排盘计算** — 自动排出天盘（九星）、地盘（三奇六仪）、人盘（八门）、神盘（八神）
- **格局判断** — 识别吉格凶格，如三奇得使、九遁、六仪击刑、伏吟反吟等
- **综合分析** — 结合用神、五行生克、门星神关系，针对具体事项给出预测和建议

## 安装

> 注意：Claude Code 从 `~/.claude/skills/` 或项目目录的 `.claude/skills/` 查找 skill。

```bash
# 安装到全局（所有项目都能用）
mkdir -p ~/.claude/skills
# 将 qimen-skill 文件夹复制到 ~/.claude/skills/qimen

# 或安装到当前项目
mkdir -p .claude/skills
# 将 qimen-skill 文件夹复制到 .claude/skills/qimen
```

## 使用

在 Claude Code 中输入以下任意关键词即可触发：

`奇门遁甲` `奇门` `遁甲` `排奇门` `起奇门局` `奇门排盘` `奇门预测` `qimen`

触发后，Skill 会逐步引导你提供起局时间和所问事项，然后进行排盘和综合断局分析。

## 文件结构

```
qimen-skill/
├── SKILL.md              # Skill 入口文件
├── references/            # 参考文件
│   ├── paipan-rules.md   # 排盘规则详解（地天人神四盘）
│   ├── jieqi-table.md    # 节气局数对照表、时辰表
│   ├── geju-table.md     # 格局表（吉格凶格、干支组合）
│   └── duanju-guide.md   # 断局指南（用神、九星、八门、八神象意）
├── LICENSE
└── README.md
```

## 声明

奇门遁甲作为中国传统文化遗产，本 Skill 仅供学习研究和娱乐参考，不构成任何决策建议。重大事项请综合考虑现实因素，理性决策。

## License

MIT
