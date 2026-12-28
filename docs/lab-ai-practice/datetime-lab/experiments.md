---
title: Java 后端日期与时间处理最佳实践——实验验证篇
description: 在 DateTime Lab 的实验归档副本里，把 45 种组合中同一笔支付的时间都改晚 1 微秒，为什么一致性检查仍会通过？本文用实验数据和故障注入结果解释如何验证 Java、JDBC 与 MySQL 的跨时区行为。
tags:
  - DateTime Lab
  - Java
  - MySQL
  - 时区
  - 自动化测试
  - AI 协作
core-principles:
  - boundary
  - reproducible
  - restraint
---

# Java 后端日期与时间处理最佳实践——实验验证篇

把 45 组实验结果放在一起比较，同一笔支付的时间全都一样。能验收了吗？这里的 45 组来自 5 种 JVM 默认时区、3 种 MySQL Global 时区和 3 种存储方案的交叉组合。

在 DateTime Lab 最后一次实验里，我和 AI 特意给校验程序出了一道题。我们复制了一份已经通过验收检查的实验归档，把 45 组中订单 O02 的最终查询响应都改晚了 **1 微秒**。

| 检查项 | 结果 |
|---|---|
| 应该出现的记录都在吗？ | 通过 |
| 支付时间符合事先写下的预期吗？ | **失败** |
| 不同环境和存储方案的返回值一致吗？ | 通过 |
| 用于检查的证据符合这次实验的要求吗？ | 通过 |

**如果只拿第一组的输出和另外 44 组比较，这个错误就会被放过去。**

这是[最终实验报告中的 FI05](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md)。改动发生在归档副本中，原始记录和数据库里的支付时间都保留原值。后面还会讲到另一种更难察觉的情况，时间真的写错了，应用读回来的值却完全正确。

在[项目介绍](/lab-ai-practice/datetime-lab/introduction)里，我提出了运行环境时区无关性这个目标。[配置篇](/lab-ai-practice/datetime-lab/configuration)和[编码篇](/lab-ai-practice/datetime-lab/coding)给出了我会在新项目里采用的做法。这一篇回答最后一个问题，**哪些实验支持这些做法，又有哪些结论还不能下？**

## 1. 先写下正确答案，再启动第一个 JVM

我做这项研究时最担心的一件事，是让 AI 写完业务代码，又让它照着业务代码生成预期结果。假如两边都把 UTC 日期当成了结算日期，整套测试很可能一路通过。

所以，我先和 AI 把订单规则和关键样本定下来。我在本地执行实验，保留日志和原始报告，AI 协助编写程序、核对实际数据、分析差异。遇到意外结果，我们会分别检查业务代码、预期和校验程序。

以最终实验为例。我们在 **2026 年 12 月** 用固定时钟模拟跨年支付。创建时刻设为 `2026-12-31T17:30:00.123456Z`，上海当地已经是 2027 年 1 月 1 日凌晨。订单有效期 30 分钟，截止时刻为 `18:00:00.123456Z`。到达截止时刻即拒绝支付。

[运行前确定的 6 笔订单](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/experiments/EXP-14-integrated-timezone-acceptance-expectations.md) 各自负责检查一条容易写错的规则。下表最后一列来自[正式运行报告](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md)，时间统一换算成 UTC，日期均为 2026 年 12 月 31 日。

| 订单 | 支付时刻 | 要检查的规则 | 实际结果 |
|---|---|---|---|
| O01 | 17:30:00.123456 | 刚创建能否立即支付 | 已支付 |
| O02 | 17:45:00.654321 | 请求用 `Z` 表示时间 | 已支付 |
| O03 | 17:45:00.654321 | 同一时刻用 `-05:00` 表达，订单号不同 | 已支付 |
| O04 | 18:00:00.123455 | 截止前 1 微秒 | 已支付 |
| O05 | 未发起 | 未支付时支付时间和结算日期应为空 | 两列均为 `NULL` |
| O06 | 18:00:00.123456 | 恰好到期，拒绝后不能留下支付记录 | 拒绝，仍未支付 |

O02 和 O03 的原始输入分别是 `17:45:00.654321Z` 和 `12:45:00.654321-05:00`。所以我们预先知道，在从该时刻开始、宽度只有 1 微秒的区间里，应该查到这两笔订单。连订单号都能写下来，就不必等程序跑完再猜该返回什么。

最终实验用[独立的 Python 模型](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/tools/integration-timezone-matrix/model.py)根据固定样本、整数微秒和地区日历生成预期。它不调用被测的 Java 方法，也不拿被测 SQL 的输出当答案。这样可以单独查出实现上的差异。至于“到期那一刻是否还可以支付”这样的业务约定，仍要由人确认。

## 2. 第一轮只换 JVM 时区，先看代码会在哪里出错

最早的实验连数据库都没接。先拿一个没有偏移量的当地时间 `2027-01-01T01:30:00.123456789`，约定它表达的是上海时间，再让两段代码解释它。

```java
LocalDateTime local = LocalDateTime.parse("2027-01-01T01:30:00.123456789");

Instant implicit = local.atZone(ZoneId.systemDefault()).toInstant();
Instant explicit = local.atZone(ZoneId.of("Asia/Shanghai")).toInstant();
long difference = Duration.between(explicit, implicit).getSeconds();
```

这段代码按 [EXP-01 的 A07](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-01-java-native-time.md) 简化。图中把报告里的偏差秒数换算为小时。这个 Java 原生实验保留纳秒，后续订单入库实验约定微秒，两处样本的精度不同。

![图 1。默认区为 UTC、上海、纽约、伦敦和加尔各答时，隐式解释分别偏后 8、0、13、8 和 2.5 小时。](./assets/experiments/01-offset.png)

在上海时区的开发机上，两种写法得到完全相同的时刻。哪怕我在这台机器上多跑一千遍，也很难发现对默认区的依赖。换到纽约，差了 46,800 秒。换到加尔各答，差了 9,000 秒。

这里测的是**同一段当地时间被解释成了不同的真实时刻**。后面还会看到相反的情况，同一笔支付在两个 MySQL 客户端里显示不同，实际时刻却没变。

### 订单有效期和自然日要分开测

[EXP-02](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-02-java-business-time.md) 用可以控制的时钟检查下单只取一次时间，再从创建时刻加上有效期。[EXP-04](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-04-java-time-boundaries.md) 选了纽约切换夏令时的两天，把有效期仍然设为 30 分钟。

| 纽约当地日期 | 创建 → 截止的当地读数 | 当地读数相减 | 真实经过 | 当天总时长 |
|---|---|---:|---:|---:|
| 2026-03-08 | 01:45 → 03:15 | 90 分钟 | 30 分钟 | 23 小时 |
| 2026-11-01 | 01:45 → 01:15 | −30 分钟 | 30 分钟 | 25 小时 |

这两个样本分别支持了编码篇里的两条做法。订单固定有效期用 `Instant` 加 `Duration`。统计自然日时，要按业务地区分别求当天与次日的起点。把这两件事都写成固定小时数，第二件就会出错。

## 3. Spring 任务设在早上 9 点，按哪边的时间算？

[EXP-03 的 A21、A22](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-03-spring-boot-time.md) 用了同一个 Cron 表达式 `0 0 9 * * *`，参考时刻固定为 `2026-12-31T17:30:00Z`。我们既直接计算了下一次计划时间，也捕获了 Spring 实际注册的触发器，核对两条路径的结果。

第一组省略 `zone`，让调度时钟的时区跟随 JVM。第二组把任务明确设为 `Asia/Shanghai`。为了方便比较，图中所有计划时间都换算成 UTC。

![图 2。省略 zone 时五组的下次计划时间从 01:00 到 14:00 UTC 不等，显式使用上海时区后都为 01:00 UTC。](./assets/experiments/02-cron.png)

我们还补了一个对照。保留不同的 JVM 默认区，把调度时钟统一设为 UTC，省略 `zone` 的任务在五组里都变成了 09:00 UTC。这样就能确认，省略任务时区时，调度器所用时钟的时区影响了计算结果。

实验验证到任务注册与计划时间计算为止。任务线程会不会延迟、停机后是否补跑、夏令时当天会不会重复执行，都需要另做测试。

### 五组都要相等的，究竟是哪些输出？

[EXP-05 综合验收](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-05-java-timezone-automation.md) 在 Windows 11 上分别运行两个 Maven 工程。每个时区启动独立测试 JVM，并从环境测试和 XML 报告确认默认时区确实生效。

| 统计对象 | 每个 JVM 默认时区 | 五个时区合计 |
|---|---:|---:|
| Java 原生工程的方法执行次数 | 45 | 225 |
| Spring Boot 工程的方法执行次数 | 15 | 75 |
| 正式业务输出 `RESULT` 行数 | 198 | 990 |

这次共有 **60 个独立测试方法，执行 300 次**，零失败、错误和跳过。990 行是用来比对的业务输出。我们按键、值和出现次数核对，合法的重复行也保留。像图 2 里故意省略时区带来的变化，就按各组预期分别检查。要求所有日志逐字相同，反而会把预期中的差别当作错误。

## 4. 接入 MySQL 后，为什么要多开一个客户端？

假设有这样一个测试。Java 写入一个 `Instant`，再查出来，两个值相等就算通过。后来有一组实验让我放弃了这个判断方法。

[EXP-08](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-08-jdbc-native-time.md) 先让驱动和数据库连接都按 UTC 工作，再故意把这条连接的 MySQL Session 改到 `-05:00`。驱动缓存的转换区仍是 UTC。写入一个 `TIMESTAMP` 后，原连接读回的值和输入一样，独立客户端查出的时间却晚了 5 小时。

[EXP-09](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-09-persistence-framework-time.md) 在连接池中复查了类似问题。下面两行都使用同一个输入 `2026-12-31T17:30:00Z`，保留报告里的时间戳秒数，方便自己复算。

| 对照 | 独立客户端查到的 Unix 秒 | 对应 UTC 时间 | 与输入的偏差 |
|---|---:|---|---:|
| 输入基准 | 1798738200 | 12 月 31 日 17:30 | 0 |
| 驱动按 UTC，Session 为 `-05:00` | 1798756200 | 12 月 31 日 22:30 | +5 小时 |
| 驱动按上海时间，Session 为 `-05:00` | 1798785000 | 1 月 1 日 06:30 | +13 小时 |

最后一行，用原池读取时仍能得到最初的时间。写入时先按上海时间展开，数据库按另一个时区理解这组数字。再走原路径读取，两次转换恰好抵消了。换一个按正确规则读取的应用，它看到的就是已经写错的时间点。

这也是为什么后来的订单实验要保留三份观察结果，分别是 HTTP 返回了什么、独立数据库客户端查到了什么，以及另一个 Java 进程从数据库重建了什么。

## 5. JDBC 参数和数据库字段是怎样选出来的？

先看驱动。[EXP-06](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-06-mysql-native-time.md) 分开改变 MySQL System、Global 和 Session。[EXP-07](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-07-mysql-field-types.md) 再用不同连接交叉写读各种字段。到 EXP-08 时，我们已经可以把驱动的转换区和实际会话时区分开记录。

| 实验编号 | `connectionTimeZone` | `forceConnectionTimeZoneToSession` | `preserveInstants` |
|---|---|---|---|
| K1 | `SERVER` | `false` | `true` |
| K2 | `LOCAL` | `true` | `true` |
| K3 | `UTC` | `true` | `true` |

在 [EXP-08 的 G07](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-08-jdbc-native-time.md) 里，三种方案的普通样本都得到预期结果。这一组做了 810 次写入和 4,248 次读取。后续完整订单实验固定使用 K3，让应用掌握自己的连接时区，驱动和实际 Session 都有明确的检查目标。**K1、K2 的驱动层结果不能直接扩展到后面的全部订单场景。**

再看字段。[EXP-12](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-12-http-time-api.md) 用一笔带 `+08:00` 的模拟支付请求实际走过 HTTP、Spring、MyBatis 和 MySQL。支付完成后，两个独立客户端用不同 Session 时区读取同一条记录。

| 支付字段 | Session 为 `+00:00` | Session 为 `+08:00` |
|---|---|---|
| `TIMESTAMP(6)` | `2026-12-31 17:45:00.654321` | `2027-01-01 01:45:00.654321` |
| `DATETIME(6)`，约定 UTC | `2026-12-31 17:45:00.654321` | `2026-12-31 17:45:00.654321` |
| `BIGINT`，单位为微秒 | `1798739100654321` | `1798739100654321` |

三种方案还原出的支付时刻都是 `2026-12-31T17:45:00.654321Z`，上海结算日都是 2027 年 1 月 1 日。第一行看起来相差 8 小时，业务结果却完全正确。结合上一节的反例就能看出，**屏幕上的时间是否相同，单独拿出来无法判断读写是否正确。**

我的新项目默认用 UTC `DATETIME(6)` 配显式 TypeHandler，主要考虑日期范围和人工查库时的可读性。三种方案都通过了指定业务样本，实验没有做索引、吞吐量或迁移成本的优劣排名。

### 超过微秒的部分，交给数据库处理可以吗？

[EXP-10](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-10-order-time-persistence.md) 有一组样本正好落在支付截止前 1 纳秒。原值为 `17:59:59.999999999Z`，截断到微秒后仍是 `17:59:59.999999Z`，进位后却到了 `18:00:00Z`。同一个输入，处理精度的方式足以改变支付结果。另一个样本在上海午夜前 1 纳秒，进位甚至会改变结算日期。

因此，在约定微秒精度的外部接口上，我们选择先校验再写入。[EXP-12](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-12-http-time-api.md) 的缺偏移量请求在 Jackson 绑定时被拒绝，无法用微秒精确表示的请求在业务层被拒绝。两次都返回 HTTP 400，均未执行订单 SQL。

## 6. 应用 A 写的订单，换应用 B 读还能对吗？

[EXP-13](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-13-cross-environment.md) 把一次订单流程拆给三个进程。A 创建订单并提交，然后退出。B 在不同的 JVM 默认区和 MySQL Global 设置下读取这笔订单，完成支付并退出。最后恢复 A 的环境，启动新进程 A′，重新查询支付结果。

三个进程使用同一个 MySQL 实例、同一张表、同一个订单号。中间没有重新造数据。这一轮实际跑了 15 条有方向的环境切换路径，每条 3 种存储方案，共 45 笔订单。这 15 条路径只覆盖了选定的环境切换方式，检验的是不同环境接力读写同一笔订单时能否得到正确结果。第 8 节的综合验收按 JVM 默认时区和 MySQL Global 时区交叉组合，在每种环境里对三种存储方案分别执行一套订单用例。

另一组实验让 A 和 B 同时运行。两个应用共用同一个数据库账号，各持有一条独立物理连接。接下来我们只改 B 的 Session，再改变 Global，最后分别重建连接。

![图 3。修改 B 的 Session 后 A 仍为 UTC。Global 改成负五区也没有改变旧连接，B 从连接 377 换到 412 后恢复 UTC。](./assets/experiments/03-session.png)

我最关心图里的第三列。Global 已改成 `-05:00`，A 仍是 `+00:00`，B 仍是 `+05:30`。另开的普通连接 400 继承了 `-05:00`。同一时刻，三个连接可以有三种状态。

B 的三次业务请求都被应用的连接检查拦截，返回 HTTP 409，没有执行订单 SQL。A 仍能正常支付和读取。B 重建连接后，连接 ID 从 377 变为 412，Session 恢复 UTC。整个过程中两个应用的 JVM 都没有重启。

遇到类似问题，我会先找到执行故障 SQL 的物理连接，核对它的 Session 和驱动状态。拿管理工具新开的连接去查 Global，很可能看不到业务连接发生了什么。

## 7. 只核对订单总数，至少会漏掉两种错误

### 7.1 总数对了，时间却写错了

[EXP-14 的 NEG02](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md) 重现了第 4 节的 5 小时偏差。正常保护逻辑先拒绝了配置不匹配的连接。为了观察错误真的落库后会怎样，我们通过隔离程序写入一笔专用的 `TIMESTAMP(6)` 反例订单。

| 检查内容 | 正确值 | 错写后独立读取 |
|---|---|---|
| 创建时刻（UTC） | 17:30:00.123456 | 22:30:00.123456 |
| 支付时刻（UTC） | 17:45:00.654321 | 22:45:00.654321 |
| 截止时刻（UTC） | 18:00:00.123456 | 23:00:00.123456 |
| 有效期 | 30 分钟 | 30 分钟 |
| 上海结算日期 | 2027-01-01 | 2027-01-01 |
| 当天上海日报的支付笔数 | 1 | 1 |

三个时刻一起偏后 5 小时，有效期仍然是 30 分钟，上海当地日期也没有变。让另一个配置正确的进程按原支付时刻查那 1 微秒，查到 0 笔。把查询窗口往后挪 5 小时，才查到这笔订单。

业务上的两个常用断言都通过了。真正暴露问题的是那个事先写下的绝对时间点。

### 7.2 整天查出 4 笔，分两段查却有 6 笔

回到最初的 6 笔订单。我们用 O02 和 O03 共同的支付时刻作分界点，把查询拆成前后两段。你可以先想一下，这两笔订单分别应该出现几次。

![图 4。两个 BETWEEN 区间分别查到 3 笔，O02 和 O03 被重复命中。左闭右开后两段分别查到 1 笔和 3 笔。](./assets/experiments/04-members.png)

图中记录了[实际执行的相邻区间查询](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md)。两段都用 `BETWEEN` 时，前段查到 O01、O02、O03，后段查到 O02、O03、O04。两段都改成 `>= start AND < end`，O02 和 O03 就只出现在后一段。

我先查两段有没有重复订单，再查合并后是否与整段订单集合相同，最后把每段的数据库计数与实际明细对一遍。即使有人把两笔相同支付时刻的订单合并成一笔，这样也能查出来。

[EXP-11](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-11-order-time-query-statistics.md) 还专门检查了没有订单的日期。上海 2027 年 1 月的一组稀疏样本中，1 日有 2 笔支付，3 日和 5 日各有 1 笔，其余日期都是 0。月报总数是 4，但只有把 31 个日期逐一对照，才能发现漏掉的空白日期，或者被错放到 4 日的那一笔。

## 8. 最终 45 种组合，实际跑了多少东西？

到 [EXP-14](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md)，我们让相同的 6 个订单场景完整经过创建、支付、拒绝、查询、过期判断和报表统计。业务区统一为上海，JDBC 使用 K3，MySQL System 固定为 UTC。变化的是下表的行、列和每格中的存储方案。

| JVM 默认时区 | Global `+00:00` | Global `+08:00` | Global `-05:00` |
|---|---:|---:|---:|
| UTC | 3/3 | 3/3 | 3/3 |
| Asia/Shanghai | 3/3 | 3/3 | 3/3 |
| America/New_York | 3/3 | 3/3 | 3/3 |
| Europe/London | 3/3 | 3/3 | 3/3 |
| Asia/Kolkata | 3/3 | 3/3 | 3/3 |

每格的 3/3 表示三种存储方案都实际执行，并且正常订单的业务值都符合独立预期。这就是 **15 组环境、45 种组合** 的由来。

每个环境中，HTTP 应用处理订单后退出，独立的 Java 读取进程再从同一个数据库查回这些订单。合计 15 个 HTTP 进程、15 个读取进程，再加 1 个专门制造错写的隔离进程。

| 正式运行记录 | 次数 | 统计口径 |
|---|---:|---|
| HTTP 请求 | 1,035 | 创建 270、支付成功 180、到期拒绝 45、查询 540 |
| 独立 MySQL 客户端观察 | 1,803 | 包含错写反例的 3 次观察 |
| Java 读取程序的动作 | 17,304 | 正常检查 17,280、反例检查 24 |
| 隔离程序的错误写入 | 1 | 单独的反例订单 |
| **合计** | **20,143** | **业务与观察动作** |

这 20,143 次动作围绕同一套小样本展开。45 组各创建 6 笔正常订单，共 270 笔，最终已支付 180 笔、未支付 90 笔。大量动作来自对同一批数据的反复核对，例如 495 个范围检查和 15,480 个分期统计结果。不能把它们当成两万多个独立测试用例。

2026 年 12 月 15 日的正式运行端到端耗时 **276.880 秒**。其中 15 组环境的实际业务阶段占 197.774 秒，故障注入占 48.191 秒，另外还有构建、启动数据库、复验及清理等步骤。这是一次验收流程的耗时，不能用总动作数除以它来估算订单系统的每秒处理能力。

## 9. 四种真实错误分别能骗过哪些检查？

下面四类反例都实际执行了业务或查询操作。它们用来证明具体的错误会怎样影响结果，和下一节在归档副本上测试校验程序的做法不同。

| 反例 | 刻意做错的地方 | 实际观察 | 补哪一项检查 |
|---|---|---|---|
| NEG01 | 用 JVM 默认区选出日期，再按上海日历查账 | 上海环境恰好查到 4 笔，另四组都查到 0 笔 | 固定业务日期预期，换 JVM 时区再测 |
| NEG02 | 驱动用 UTC，Session 改成 `-05:00` 后隔离错写 | 实际时刻偏后 5 小时，日报仍有 1 笔 | 独立查库，核对原始时间点 |
| NEG03 | 日期选对了，却按 UTC 零点切分上海日报 | 创建、支付、计划截止从 6、4、6 变为 0、0、0 | 检查传给 SQL 的两个实际时刻 |
| NEG04 | 两段相邻区间都含分界点 | 4 笔支付分段相加得到 6 笔 | 核对明细、交集和并集 |

NEG01 和 NEG03 最容易混淆。它们都能让一张本该有 4 笔支付的日报变成空表。前者查成了 12 月 31 日，后者查的确实是 1 月 1 日，却把起点算晚了 8 小时。

所以我现在看这类日志时，希望同时看到业务日期、业务地区、实际查询起点和终点。单独一条“2027-01-01 查到 0 笔”，还不足以判断问题出在哪一层。

## 10. 谁来检查 AI 写的校验程序？

它确实出过错。最终实验第一次小规模预演时，订单业务已经跑完，Python 校验程序却报错了。它把一个映射传给了 `Counter`，本来想统计键出现的次数，却让映射里的值充当了计数。

我们保留了[首次失败记录](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/tools/integration-timezone-matrix/README.md)，修复按键计数的逻辑，补了回归测试。业务 Java 代码和独立预期都没有改。第二次预演和正式运行使用同一版代码，首次失败不计入正式通过的结果。

这个问题能直接报错，还算好找。我更担心的情况是，校验程序顺利跑完，却漏掉了错误。为此，我们在正式归档的副本上做了 10 类故障注入，分别看四项检查能不能作出预期判断。

- **覆盖完整**　规定要跑的环境和记录是否齐全，有无缺项、重复或跑错环境？
- **结果正确**　每个实际值、订单成员和分期统计是否符合事先确定的预期？
- **跨组一致**　同类业务结果在应该相同的环境和存储方案之间是否一致？
- **证据有效**　实际连接、历史依据和归档完整性是否符合验收要求？

![图 5。十类归档故障注入的四项检查结果。FI05 只在正确性上失败，FI08 和 FI09 只在证据有效性上失败。](./assets/experiments/05-faults.png)

图中橙色表示校验程序拒绝了被修改的数据，灰色表示缺少可靠前提，对应的检查项未评估。10 类注入均触发了预期诊断。完整记录见[故障注入实现](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/tools/integration-timezone-matrix/fault_suite.py)和[正式报告第 5 节](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md)。

对我来说，最有价值的是下面三次对照。

1. **FI04，只改一组。** 把 O02 的支付时间从 `.654321` 改到 `.654322`，与独立预期不同，与其他组也不同。正确性和一致性同时失败。
2. **FI05，45 组一起改。** 同样多出 1 微秒，这一次各组之间没有差异，一致性重新通过。独立预期仍是原值，所以正确性继续失败。
3. **FI06，保留数量，替换成员。** 把原本查出的 O02、O03 换成 O02、O04。数量依然是 2，校验程序根据订单号发现了错误。

这就回答了开头的问题。跨环境比较可以发现差异，但只有独立预期才能告诉我，哪一个值符合业务规则。反过来，独立预期也可能被人写错，所以要保留原始请求、数据库值和实际响应，允许别人回头核对。

## 11. 在自己的项目里，先复现哪几个实验？

如果只给现有项目增加一组回归测试，我会从 O02 和 O03 开始。它们既能检查跨年结算，也能检查同一微秒发生的两笔支付有没有丢失。

1. **先写期望值。** 两笔订单的支付时刻都应为 `2026-12-31T17:45:00.654321Z`，结算日期都是 `2027-01-01`。按订单号断言两个成员，保留原始输入的不同偏移量作为测试数据。
2. **用一个进程写。** 在隔离测试库里创建这两笔订单，按第 1 节的规则固定创建时间。通过实际接口支付并提交事务，保留请求与响应。
3. **从应用外面读。** 用数据库客户端独立确认存储值。如果选择 UTC `DATETIME(6)`，就应该读到 `2026-12-31 17:45:00.654321`。如果用 `TIMESTAMP(6)`，先记录客户端 Session 时区再核对。
4. **换一个默认时区重启。** 保留同一批数据，重新查询。检查支付时刻、上海结算日和日报成员。如果测试只装了这两笔订单，上海元旦的支付笔数应为 2，不能照抄六单实验中的 4。
5. **故意让一条断言失败。** 只在测试副本里把期望的订单号改错一个，观察测试能否指明缺少和多出的订单。测试如果仍然通过，先检查它到底断言了什么。

### 复现仓库里的 Java 实验

只想验证图 1 的读者，可以直接运行下面这个小程序。它按 A07 的时间样本和比较公式改写，保存为 `ZoneCheck.java`，只依赖 JDK。

```java
import java.time.*;

public class ZoneCheck {
    public static void main(String[] args) {
        LocalDateTime local = LocalDateTime.parse("2027-01-01T01:30:00.123456789");
        Instant expected = Instant.parse("2026-12-31T17:30:00.123456789Z");
        Instant shanghai = local.atZone(ZoneId.of("Asia/Shanghai")).toInstant();
        if (!shanghai.equals(expected)) {
            throw new AssertionError("Unexpected Shanghai instant");
        }

        ZoneId zone = ZoneId.systemDefault();
        Instant actual = local.atZone(zone).toInstant();
        long seconds = Duration.between(expected, actual).getSeconds();
        System.out.printf("%s  %s  delta=%d s%n", zone, actual, seconds);
    }
}
```

在文件所在目录用 Git Bash 执行这一行，每个时区都会启动一个独立进程。

```bash
for zone in UTC Asia/Shanghai America/New_York Europe/London Asia/Kolkata; do java -Duser.timezone="$zone" ZoneCheck.java || break; done
```

按命令中的顺序，偏差应依次为 `28800`、`0`、`46800`、`28800`、`9000` 秒。

想继续跑两个 Java 工程的完整时区测试，可以阅读 [EXP-05 工具说明](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/tools/timezone-matrix/README.md)。确认本地环境与实验基线匹配、工作树干净后，在仓库根目录执行下面的命令。

```bash
python tools/timezone-matrix/run.py
```

正式被测提交为 [bf72c8d](https://github.com/valuetodays/datetime-lab/commit/bf72c8d8de7a9af2e9ae799de201e98fb5e7e951)，环境为 Windows 11、Temurin 25.0.2、Maven 3.9.11、Python 3.12.7、tzdb 2025b。原报告记录的工具自测和矩阵执行阶段约 65 秒，后续报告和故障注入另计。首次下载依赖请额外留出时间。运行记录保存在 `local-reports/EXP-05/`，失败时先查对应组的 `console.log` 和 `validation.json`。

包含 MySQL 的 [EXP-14](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/experiments/EXP-14-integrated-timezone-acceptance.md) 使用专用虚拟机和独立容器，会切换 Global 并清理实验资源。历史运行绑定了特定版本、预期清单和环境检查。想看完整过程，可以从[正式被测代码](https://github.com/valuetodays/datetime-lab/tree/363712770fbd4d165d4af7870b10d84f47fd0d7e/tools/integration-timezone-matrix)和[实际报告](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md)入手。不要把实验控制程序指向共享数据库或生产环境。

## 12. 最后，我会把哪些结论带回项目？

截至 2026 年 12 月 15 日，[综合验收记录](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/objectives/OBJ-01-acceptance.md)列出的 14 项正式实验、83 个研究子项和 8 项总体验收标准，在立项范围内均已通过。Java 应用层 34 项，MySQL 持久化层 49 项。我把前两篇文章中最常用的几项建议和对应实验列在下面。

| 我会采用的做法 | 支持它的实验 |
|---|---|
| 真实事件用 `Instant`，业务日期用显式地区计算，固定时长和自然日分开处理 | [EXP-01](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-01-java-native-time.md)、[EXP-02](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-02-java-business-time.md)、[EXP-04](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-04-java-time-boundaries.md) |
| 调度指定业务区，用独立 JVM 校验，分别检查固定值和预期变化 | [EXP-03](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-03-spring-boot-time.md)、[EXP-05](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-05-java-timezone-automation.md) |
| 核对驱动与当前 Session，独立查库，验证连接池复用和重建 | [EXP-06](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-06-mysql-native-time.md) 至 [EXP-09](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-09-persistence-framework-time.md)、[EXP-13](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-13-cross-environment.md) |
| 支付前校验微秒精度，查询用左闭右开，按订单号核对报表 | [EXP-10](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-10-order-time-persistence.md) 至 [EXP-12](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-12-http-time-api.md)、[EXP-14](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md) |

最后的订单实验使用 Ubuntu 24.04.4、JDK 25.0.2、Spring Boot 3.5.16、MyBatis 和 MyBatis-Plus 3.5.19、HikariCP 6.3.3、Connector/J 26.10.0、MySQL 8.4.11。Linux 和 MySQL System 时区固定为 UTC。早期原生实验改变过 MySQL System，完整订单流程没有遍历所有操作系统和容器时区。

在这些条件下，**不必把所有 JVM 默认时区和 MySQL Global 统一为 UTC，也能得到正确且一致的业务结果。** 前提是应用明确每个时间字段的含义，控制自己的连接，按约定进行转换，并且验证这些约定确实生效。

这些结果回答不了其他数据库和驱动版本会怎样，也没有验证生产并发、跨实例迁移、系统时钟漂移或真实支付渠道的回调与补偿流程。

回到开头的 1 微秒。对这次 AI 协作，我最看重的一件事，是把“哪一笔订单应该出现在今天的日报里”写成了程序运行之前就能回答的问题。以后即使换了驱动、改了映射，或者让 AI 重写了查询，我仍然可以拿那 6 笔订单，一笔一笔地对。

---

**资料与图表来源**　[实验报告索引](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/README.md) · [独立预期](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/experiments/EXP-14-integrated-timezone-acceptance-expectations.md) · [验证程序](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/tools/integration-timezone-matrix/verify.py) · [Java 后端日期与时间管理工程规范 V1.0](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/standards/README.md)

图 1 至图 5 依据仓库正式报告重新绘制。图 1 将秒换算为小时，图 4 结合运行前的成员清单和报告确认的实际查询结果，图 5 展示归档副本的校验结果。本文引用历史集成实验的实测记录，未重新执行整套数据库实验，也未重新审查保存在本地的原始归档。
