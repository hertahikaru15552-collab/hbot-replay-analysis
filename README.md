# H-Bot 机器人拳击赛事回放与评测

赛事复盘项目。用模型 SHA-256 和红蓝方顺序识别比赛，按胜平负、得分与跌倒次数汇总，区分重复记录、同模型对局及存在比分冲突的配对。附原项目的离线汇总代码、第二轮的 54 条比分记录和选手版本清单。

## 比分复算

公开代码的输入是比赛结束后导出的比分和模型清单。Python 按红蓝方顺序分组，对比分去重、检查冲突并汇总胜平负。此次重新运行[统计脚本](assemble_results.py)，54 条输入得到 54 组有效异模型有序配对，比分冲突为 0 组。

~~~sh
python assemble_results.py data/verified-scores.json data/finalists.sha256 --out results.json
~~~

主页 15 秒短片按官方导出的 NK6V 场次逐帧重现。Alain 是蓝方、提交编号 302，终场以 1000–56 获胜。57.32 秒时裁判因红方倒地判定 KO，蓝方当局有效命中为 0。后续推荐版在同机 16 场标准测试中取得 5 胜 7 平 4 负、己方零跌倒；这是另一个版本的本地结果。

[项目主页与视频](https://hertahikaru15552-collab.github.io/projects/hbot-replay-analysis/)
