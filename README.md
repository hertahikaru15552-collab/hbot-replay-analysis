# H-Bot 机器人拳击赛事回放与评测

赛事复盘项目。用模型 SHA-256 和红蓝方顺序识别比赛，按胜平负、得分与跌倒次数汇总，区分重复记录、同模型对局及存在比分冲突的配对。附原项目的离线汇总代码、第二轮的 54 条比分记录和选手版本清单。

~~~sh
python assemble_results.py data/verified-scores.json data/finalists.sha256 --out results.json
~~~

主页录像为提交 302 的官方平台仿真。后续推荐版在同机 16 场标准测试中取得 5 胜 7 平 4 负、己方零跌倒；这是另一个版本的本地结果。

[项目主页与视频](https://hertahikaru15552-collab.github.io/projects/hbot-replay-analysis/)
