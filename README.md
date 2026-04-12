# 奇门遁甲 Skill v3

基于 Claude Code 的奇门遁甲排盘与预测分析工具。

## 核心设计理念

**排盘交给代码，断局交给 Claude。**

- 排盘是确定性计算 → Python 脚本 0.1 秒完成，100% 准确
- 断局是综合分析 → Claude 擅长的语义理解和知识运用

## 功能

- **自动排盘** — Python 脚本输入时间即出完整盘面（天地人神四盘）
- **九宫格展示** — 格式化文本输出 + JSON 数据
- **综合断局** — 格局判断、五行生克、用神分析、吉凶预测

## 安装

```bash
# 全局安装
git clone https://github.com/你的用户名/qimen-skill ~/.claude/skills/qimen

# 或项目级安装
mkdir -p .claude/skills
git clone https://github.com/你的用户名/qimen-skill .claude/skills/qimen
```

## 使用

在 Claude Code 中输入关键词触发：

`奇门遁甲` `奇门` `排奇门` `奇门排盘` `奇门预测` `qimen`

也可以直接运行脚本：
```bash
python3 scripts/qimen_paipan.py 2026 4 11 15
```

## 文件结构

```
qimen-skill/
├── SKILL.md                       # 主入口
├── scripts/
│   └── qimen_paipan.py           # ★ 排盘脚本（核心）
├── references/
│   └── duanju-guide.md           # 断局指南（格局、象意、用神）
├── LICENSE
└── README.md
```

## 与 v1/v2 的区别

| | v1/v2 | v3 |
|---|---|---|
| 排盘方式 | Claude 查表推算 | Python 脚本计算 |
| 排盘速度 | 5-15分钟 | < 1秒 |
| 排盘准确性 | 不稳定 | 确定性计算 |
| Claude 职责 | 排盘+断局 | 仅断局分析 |
| 响应速度 | 很慢 | 快 |

## 声明

奇门遁甲作为中国传统文化遗产，本 Skill 仅供学习研究和娱乐参考。

## License

MIT
