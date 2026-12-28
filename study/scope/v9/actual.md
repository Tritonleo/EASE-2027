# 按位置核对开发者实际改动

这是看过[逐项移除结果](omissions.csv)后做的人工核对。只记录差异中可见的代码，不能由此还原作者意图。表中的行号取跨版前的父提交。S 统一添加局部 `any`，真实版本还可能同时改变逻辑、接口和文件组织。

| 组别 | 项目与提交 | 旧文件和行号 | 实际变化 |
|---|---|---|---|
| 主组 | [KiwiTalk 升级](https://github.com/KiwiTalk/KiwiTalk/commit/50341f56f7a70fe2cd0088e197e48552f8b2ac01) | login.ts 56、ChatPage.tsx 71 | 两处加 `any`，在新文件第 81、72 行 |
| 主组 | [KiwiTalk 同次升级](https://github.com/KiwiTalk/KiwiTalk/commit/50341f56f7a70fe2cd0088e197e48552f8b2ac01) | DeviceRegistration.tsx 81、LoginPage.tsx 130 | 两处保留未标注变量，在新文件第 90、148 行用 `instanceof Error` 判断后再使用 |
| 主组 | [ryuko 升级](https://github.com/chakany/ryuko/commit/648e09ed331e80d4cd0aa80296ab7cf13bc1eb34)及[第 3 个后续提交](https://github.com/chakany/ryuko/commit/eee593ec654242ea7f11c76fbdd94a0fc4cef157) | panel.ts 200、357 和 npm.ts 91 | 升级时相关文件未改。463 秒后加 3 个 `any`，npm.ts 还改为重新抛出异常 |
| 主组 | [ryuko 同次后续提交](https://github.com/chakany/ryuko/commit/eee593ec654242ea7f11c76fbdd94a0fc4cef157) | db.ts 182 | 升级时未改，随后移除 getGuildXp 的异常包装 |
| 补查 | [linkedcomponents-ui](https://github.com/City-of-Helsinki/linkedcomponents-ui/commit/2a7b62a8a4f4c2d4a4f287c554702463272cd96b) | useUpdateRecurringEventIfNeeded.tsx 151 | 保留 catch 变量，在第 154 行使用类型断言 |
| 补查 | [CrownBot](https://github.com/d-shaun/CrownBot/commit/3c8cc8e96fad4d51dd11ded5c11997caad08beff) | Command.ts 147、eval.ts 27 | 两处均改为局部 `any`，对应新文件第 161、31 行 |
| 补查 | [masto.js](https://github.com/neet/masto.js/commit/88f3eaff61a29993a8c36e7ba9d2154908cae0de) | http-axios-impl.ts 57 | 整个文件未改。第 58 行已有 `axios.isAxiosError`。恢复锁定声明后，S 不再选中该位置 |

两项主组输入共有 8 处被选中。按上表两个不同的观察时点，5 处出现局部 `any`，2 处使用运行时类型判断，1 处移除异常包装。若只看升级当天则仅有 2 处出现局部 `any`。P250 的后续观察时点是事后追查得到的，不可将上述比例作为预测准确率。P250 的三个相关文件从升级前到该后续提交的直接父均保持相同 Git 对象。
