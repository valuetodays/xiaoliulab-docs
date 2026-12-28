---
title: Java 后端日期与时间处理最佳实践——编码篇
description: 从两笔相差 1 微秒的模拟支付出发，用 Java 实现订单创建、支付截止判断、结算日期和日月年统计，结合 DateTime Lab 的跨年与夏令时实验说明如何编写可重复的时间测试。
tags:
  - DateTime Lab
  - Java
  - 日期与时间
  - 时区
  - Spring Boot
  - 自动化测试
  - AI 协作
core-principles:
  - boundary
  - reproducible
  - restraint
---

# Java 后端日期与时间处理最佳实践——编码篇

一笔订单有效期 30 分钟，用户恰好在满 30 分钟的那一刻支付，系统该不该接受？

我在 DateTime Lab 里给两笔模拟订单设置了相同的截止时刻。它们发起支付的时间只差 **1 微秒**。

| 订单 | 支付请求携带的时间（UTC） | 实验结果 |
|---|---|---|
| O04 | `18:00:00.123455` | 支付成功 |
| O06 | `18:00:00.123456` | 拒绝支付，订单保持未支付 |

这组数据来自 2026 年 12 月做的[跨年订单实验](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md)。当时我们约定，订单创建后立即可以支付，到达截止时刻就停止接受支付。两笔订单的截止时刻都是 `18:00:00.123456`。如果先对这两个时刻调用 `toEpochMilli()`，它们就都只剩下 `.123` 秒。按同一条截止规则比较，O04 也会被拒绝。

[上一篇配置实践](/lab-ai-practice/datetime-lab/configuration)讲了怎样让接口、JDBC 和数据库保留微秒。这一篇沿着同一笔订单往下写，看看业务代码怎样用好这些时间值。

> **想先看完整代码？** [第 14 节](#demo)有一个只依赖 JDK 的单文件示例，可以直接运行。前面的代码按业务问题拆开讲，链接指向实验源码和对应报告。

想先动手，可以直接运行[单文件示例](#runnable-example)。它用 OpenJDK 21 复现订单截止规则；采用 JDK 25 的正式综合实验还覆盖 HTTP 接口、JDBC 和 MySQL，详见[实验验证篇](/lab-ai-practice/datetime-lab/experiments)。

## 1. 先决定字段表达什么，再选 Java 类型

拿到订单需求，我会先问清楚“支付时间”和“结算日期”分别从哪里来。前者由支付事件确定，后者依赖结算规则。即使今天恰好能从一个字段推算出另一个，代码里也应该把两个概念分开。

| 业务问题 | Java 类型 | 例子 |
|---|---|---|
| 订单在哪一刻创建、支付、到期？ | `Instant` | `2026-12-31T17:45:00.654321Z` |
| 支付请求用什么偏移量表达这一刻？ | `OffsetDateTime` | `2027-01-01T01:45:00.654321+08:00` |
| 按哪个地区的日历结算？ | `ZoneId` | `Asia/Shanghai` |
| 算哪一天的账？ | `LocalDate` | `2027-01-01` |
| 从下单到失效允许经过多久？ | `Duration` | `Duration.ofMinutes(30)` |
| 用户预约当地几点？ | `LocalDateTime` 与 `ZoneId` | 纽约当地 01:30，另行判断是否有歧义 |

我会把这套区分写进方法签名。比如处理支付的方法接收 `Instant paidAt`，查询结算单的方法接收 `LocalDate settlementDate`。调用方要把支付时刻变成结算日，就必须明确按哪个地区来算。

## 2. 获取当前时间，只读一次时钟

创建订单时，下面的代码看起来很自然。

```java
Instant createdAt = Instant.now();
Instant expiredAt = Instant.now().plus(Duration.ofMinutes(30));
```

它读了两次时钟。如果两次读取之间线程暂停，暂停的时间也会算进订单有效期。另一个麻烦是，做边界测试时很难让时间刚好停在需要的那一微秒。

我会把 `Clock` 注入服务。普通 Spring Boot 项目可以按照 [STD-02](https://github.com/valuetodays/datetime-lab/blob/main/docs/standards/STD-02-clock-and-zone.md) 提供一个 Bean。

```java
@Configuration
class TimeConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

创建订单时读取一次，按项目约定把应用自产的时间截到微秒，然后从这个值算出截止时间。

```java
Instant createdAt = clock.instant().truncatedTo(ChronoUnit.MICROS);
Instant expiredAt = createdAt.plus(Duration.ofMinutes(30));
```

[实验的订单服务](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/lab/business/OrderTimeService.java)直接读取一次 `clock.instant()`，因为注入的固定时钟已经对齐到微秒。[订单测试](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/test/java/io/github/valuetodays/datetime/order/OrderContractTest.java)还专门用一个计数时钟断言创建过程只读取一次。上面的截断来自工程规范，适合本项目自己产生的时间。外部传来的支付时间采用第 5 节的校验方式。

## 3. 明确业务时区，给“今天”一个上下文

下面的固定时钟能复现订单实验里的创建时刻。

```java
Clock clock = Clock.fixed(
        Instant.parse("2026-12-31T17:30:00.123456Z"),
        ZoneOffset.UTC);
ZoneId businessZone = ZoneId.of("Asia/Shanghai");

Instant now = clock.instant();
LocalDate utcDate = now.atZone(ZoneOffset.UTC).toLocalDate();
LocalDate businessDate = now.atZone(businessZone).toLocalDate();
```

同一个 `now`，得到的 `utcDate` 是 2026 年 12 月 31 日，`businessDate` 是 2027 年 1 月 1 日。

这里还有个容易忽略的写法。即使已经注入了 UTC 时钟，调用 `LocalDate.now(clock)` 得到的仍是这个时钟所在时区的日期。要的是上海的“今天”，就得用上海的日历。

[实验启动代码](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/ordercross/Exp13Main.java)把业务区固定为上海。实际项目如果按商户配置结算地区，我会在下单时确定该订单适用的地区，并随订单保存。配置缺失时应按业务规则明确处理，不能悄悄回退到 `ZoneId.systemDefault()`。

## 4. 设计订单对象，把截止条件写在一个地方

下面是 [Order.java](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/lab/business/Order.java) 中的核心约束。实验用不可变的 `record` 表示订单，未支付时 `paidAt` 为 `null`。

```java
public record Order(
        String orderId,
        Instant createdAt,
        Instant expiredAt,
        Instant paidAt,
        ZoneId businessTimeZone) {

    public Order {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(createdAt);
        Objects.requireNonNull(expiredAt);
        Objects.requireNonNull(businessTimeZone);

        if (!expiredAt.isAfter(createdAt)) {
            throw new IllegalArgumentException("Invalid deadline");
        }
        if (paidAt != null &&
                (paidAt.isBefore(createdAt) || !paidAt.isBefore(expiredAt))) {
            throw new IllegalArgumentException("Payment outside validity window");
        }
    }
}
```

支付允许区间是 `[createdAt, expiredAt)`。左边包括创建时刻，右边排除截止时刻。创建已支付订单对象时要通过这项检查，从数据库恢复订单时也会走同一个构造方法。

为什么不用实体里的 `expiredAt` 直接判断订单已经过期？因为实验给每笔订单都保留了原定截止时刻，即使它在第一分钟就付了款。这个字段表达的是计划截止时间，订单状态还得看支付记录。

## 5. 接收支付时间，先确认偏移和精度

下面两条请求分别来自模拟订单 O02 和 O03。

```json
{"paidAt":"2026-12-31T17:45:00.654321Z"}
```

```json
{"paidAt":"2026-12-31T12:45:00.654321-05:00"}
```

它们表达的是同一时刻。实验用 [PaymentRequest](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/orderapi/PaymentRequest.java) 上的自定义 Jackson 解析器接收带偏移的字符串，在[支付服务](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/orderapi/Exp12OrderService.java)中转为 `Instant`。把服务里的检查整理成一个方法，写法如下。

```java
static Instant paymentInstant(OffsetDateTime input) {
    if (input == null) {
        throw new IllegalArgumentException("paidAt is required");
    }
    Instant paidAt = input.toInstant();
    if (paidAt.getNano() % 1_000 != 0) {
        throw new IllegalArgumentException("Sub-microsecond precision");
    }
    return paidAt;
}
```

1 微秒等于 1,000 纳秒。取模检查回答的是“这个值能否精确保存到微秒”。`.123456789` 会被拒绝，`.123456000` 能通过。如果接口还要求原文最多六位小数，就要在解析字符串时额外检查位数。[精度规范](https://github.com/valuetodays/datetime-lab/blob/main/docs/standards/STD-06-time-precision.md)把这两项要求分开了。

[EXP-12](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-12-http-time-api.md) 中，缺偏移量的请求在 Jackson 绑定阶段被拒绝，精度不符的请求在业务层被拒绝。两种情况都返回 HTTP 400，均未执行订单 SQL。异常到 HTTP 状态码的映射需要应用自己处理。

回到 O02 和 O03。转成 `Instant` 之后，两笔支付的时间完全相等，但订单号不同。**用支付时间作为 Map 的唯一键，会让其中一笔消失。**

## 6. 订单有效期 30 分钟，怎么算才准确？

在实验的固定时长规则下，计算截止时间只需要创建时刻和有效期。

```java
Duration validity = Duration.ofMinutes(30);
Instant expiredAt = createdAt.plus(validity);
```

如果先把创建时刻转为当地时间，再用两个 `LocalDateTime` 相减，会发生什么？[纽约夏令时实验](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-04-java-time-boundaries.md)给了两组很直观的结果。

| 纽约当地日期 | 创建时钟读数 | 截止时钟读数 | 直接相减 | 实际经过 |
|---|---|---|---:|---:|
| 2026-03-08 | 01:45 | 03:15 | 90 分钟 | 30 分钟 |
| 2026-11-01 | 01:45 | 01:15 | −30 分钟 | 30 分钟 |

第二行里，01:45 采用 `-04:00`，之后时钟回拨，01:15 已经采用 `-05:00`。把它们换成 UTC，分别是 05:45 和 06:15。要核对订单实际有效期，直接用 `Duration.between(createdAt, expiredAt)`。

## 7. 区分“允许支付”和“当前已过期”

处理一条支付记录时，我关心支付发生时是否仍在允许区间内。定时检查待支付订单时，我关心检查这一刻订单是否仍未支付且已到期。

[OrderTimeService](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/lab/business/OrderTimeService.java) 把第二个问题写成了一个可以指定检查时刻的方法。

```java
static boolean isExpired(Order order, Instant now) {
    Objects.requireNonNull(now);
    return order.paidAt() == null && !now.isBefore(order.expiredAt());
}
```

把检查时刻作为参数，批量处理一组订单时就能共用同一个 `now`。测试时也不用真的等待 30 分钟。

| 检查时刻 | 未支付订单 | 已经在有效期内支付的订单 |
|---|---|---|
| 截止前 1 微秒 | 未过期 | 未过期 |
| 恰好到达截止时刻 | 已过期 | 未过期 |
| 截止后 1 微秒 | 已过期 | 未过期 |

注意等号的位置。只写 `now.isAfter(expiredAt)` 会漏掉恰好到期的那一刻。只检查时间又会把已经支付的订单判为过期。

**支付事件时间和服务收到回调的时间也要分开。** 实验按请求中给出的支付时刻判断有效期。真实渠道的回调如果晚到，应该信任哪个字段、已经关闭的订单怎样处理，要由渠道协议和业务规则决定。这次实验没有验证真实渠道的迟到回调、退款或补偿流程。

## 8. 计算结算日期，使用订单保存的业务时区

这组订单按上海自然日结算。用户可以用其他时区查看订单，结算日期仍然由支付时刻和订单保存的地区决定。未支付订单还没有结算日期。

```java
static Optional<LocalDate> settlementDate(Order order) {
    return Optional.ofNullable(order.paidAt())
            .map(paid -> paid.atZone(order.businessTimeZone()).toLocalDate());
}
```

O03 的支付请求里写着 12 月 31 日，偏移量为 `-05:00`。如果直接对请求中的 `OffsetDateTime` 调用 `toLocalDate()`，会把它算进 12 月 31 日。按订单的 `Asia/Shanghai` 计算，结算日期是 **2027 年 1 月 1 日**。

### 支付成功时，时间和日期一起写

下面保留了 [Exp12OrderService.pay](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/orderapi/Exp12OrderService.java) 中与 UTC `DATETIME(6)` 这一种存储方式有关的步骤。假设方法处于事务中，`parsed` 是请求中解析出的 `OffsetDateTime`。

```java
Instant payment = paymentInstant(parsed);
Exp12OrderRow stored = select("dt", orderId);
if (stored == null) {
    throw new OrderNotFoundException(orderId);
}
Order unpaid = stored.order();
Order paid = timeService.markPaid(unpaid, payment);
LocalDate date = timeService.settlementDate(paid).orElseThrow();

Exp12OrderRow update = new Exp12OrderRow(paid, date);
int count = mapper.payDt(update);
if (count != 1) {
    throw new IllegalStateException("Unexpected update count: " + count);
}
```

[实验 Mapper](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/resources/mapper/exp12/Exp12OrderMapper.xml) 在同一条更新语句里写入 `paid_at` 和 `settlement_date`，条件包含 `order_id` 和 `paid_at IS NULL`。如果影响行数为 0，就要检查订单是否仍存在、是否已由另一个请求完成支付。这里没有实现完整的支付幂等处理。

### 查订单时，把两个值对一遍

[Exp12OrderRow](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/orderapi/Exp12OrderRow.java) 把表里的 `business_time_zone` 文本还原为 `ZoneId`，然后重建订单。实验还在查询时复算了一遍结算日期。

```java
Order order = row.order();
LocalDate expected = timeService.settlementDate(order).orElse(null);
if (!Objects.equals(expected, row.settlement)) {
    throw new IllegalStateException("Settlement date mismatch");
}
```

这条断言很适合放进集成测试。它能发现时间点写对了、结算日却按服务器当地日期计算的错误。对有截单时间、节假日及历史规则版本的系统，复核时必须使用那笔订单适用的规则。

## 9. 查询某一天的支付订单

需求是“查上海 2027 年 1 月 1 日支付的订单”。我先在 Java 里把这一天转换为两个时间点，再交给 Mapper。

```java
LocalDate date = LocalDate.of(2027, 1, 1);
ZoneId zone = ZoneId.of("Asia/Shanghai");

Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
```

| 边界 | 上海时间 | 传给 Mapper 的 UTC 时刻 |
|---|---|---|
| 包含当天起点 | 2027-01-01 00:00 | `2026-12-31T16:00:00Z` |
| 排除次日起点 | 2027-01-02 00:00 | `2027-01-01T16:00:00Z` |

这里复用配置篇的 `UtcInstantTypeHandler`。下面的查询假定一张独立的实验表里只有本次要统计的订单，Mapper 参数名为 `start` 和 `end`。原始[查询 XML](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/resources/exp14/Exp14QueryMapper.xml) 还按实验组过滤订单。

```xml
<select id="findPaidOrderIds" resultType="java.lang.String">
    SELECT order_id
    FROM exp12_order_dt
    WHERE paid_at &gt;= #{start,jdbcType=TIMESTAMP,typeHandler=com.example.time.UtcInstantTypeHandler}
      AND paid_at &lt;  #{end,jdbcType=TIMESTAMP,typeHandler=com.example.time.UtcInstantTypeHandler}
    ORDER BY order_id
</select>
```

如果问的是“查结算日期为 1 月 1 日的订单”，已经有独立的 `DATE` 列，就直接传 `LocalDate`。例如用 `settlement_date = #{date,jdbcType=DATE}`。查询一段结算日期时，同样可以用左闭右开的日期区间。

### 为什么不用 BETWEEN？

我们把 4 笔支付按一个中间时刻分成两段，分界点恰好是 O02 和 O03 的共同支付时刻。下面是 [EXP-14 的 Q04、Q05 和 NEG04](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md) 实际查到的订单。

| 查询方式 | 前一段 | 后一段 | 两段笔数之和 |
|---|---|---|---:|
| 两段都用 `BETWEEN` | O01、O02、O03 | O02、O03、O04 | 6 |
| 两段都用 `>= start AND < end` | O01 | O02、O03、O04 | 4 |

用 `BETWEEN` 时，两段查询都把分界点算进去了。把上限写成 `23:59:59.999` 也有问题，微秒列还可能出现 `23:59:59.999001`。直接排除下一段的起点，就不用猜这一段能表示的最后一刻。

另一个常见写法是 `start.plus(Duration.ofHours(24))`。对上面的上海样本它恰好正确，但纽约 2026 年 3 月 8 日只有 23 小时，11 月 1 日有 25 小时。对自然日，分别求当天和次日的起点。

## 10. 写月报、年报，先确定统计的是哪个字段

在最终实验的每组 6 笔订单里，同一个上海业务日可以得到下面几种统计。它们的区别在字段和业务含义。

| 要回答的问题 | 判断依据 | 样本结果 |
|---|---|---:|
| 当天创建了多少笔？ | `created_at` 落在当天 | 6 |
| 当天支付了多少笔？ | `paid_at` 落在当天 | 4 |
| 结算日期是当天的有多少笔？ | `settlement_date` 属于当天 | 4 |
| 原定截止时刻落在当天的有多少笔？ | `expired_at` 落在当天 | 6 |
| 到达截止时刻时，有多少笔未支付且已过期？ | 逐笔执行第 7 节的判断 | 2 |

最后两行相差 4 笔。拿第四行的 SQL 去做“未支付过期订单”统计，区间写得再准确，报表也会出错。

确定字段以后，月报和年报就能共用[实验里的 BusinessCalendar](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/lab/business/BusinessCalendar.java)。它的 `month` 和 `year` 方法都从日历的第一天出发。

```java
BusinessCalendar calendar = new BusinessCalendar(clock, businessZone);
TimeRange month = calendar.month(YearMonth.of(2027, 1));
TimeRange year = calendar.year(Year.of(2027));
```

上面两个类是项目代码。拆开看，月报的边界就是下面这两行。

```java
Instant start = monthLabel.atDay(1).atStartOfDay(zone).toInstant();
Instant end = monthLabel.plusMonths(1).atDay(1).atStartOfDay(zone).toInstant();
```

其中 `monthLabel` 是 `YearMonth`。年报用 `Year.atDay(1)` 和下一年的第一天。[EXP-04](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-04-java-time-boundaries.md) 里，2027 年 1 月的上海业务月起点是 `2026-12-31T16:00:00Z`。加 30 天得到 `2027-01-30T16:00:00Z`，比真正的月末边界整整早一天。

我会给报表保留两类测试。第一类检查相邻区间没有重复订单，各段合在一起也没有漏单。第二类对照具体订单号。只断言 `COUNT(*) = 2`，分不清查到的是 O02、O03，还是 O02、O04。

## 11. 定时任务写明业务地区

如果约定每天上海时间上午 9 点运行，Spring 的计划可以这样写。

```java
@Scheduled(cron = "0 0 9 * * *", zone = "Asia/Shanghai")
public void runDailyReport() {
    // 在这里调用报表服务。
}
```

[EXP-03](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-03-spring-boot-time.md) 把参考时间固定在 `2026-12-31T17:30:00Z`，在 5 种 JVM 默认时区下检查注册到 Spring 的任务。显式指定上海时区后，算出的前两次计划时间都是 `2027-01-01T01:00:00Z` 和 `2027-01-02T01:00:00Z`。省略 `zone` 时，结果会受调度器使用的时钟时区影响。

这里验证到了[任务注册和下次计划时间计算](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/spring-boot-lab/src/test/java/io/github/valuetodays/datetime/springlab/ExplicitCronTest.java)。调度线程有没有准时执行、停机后怎样补跑、重复执行怎样处理，需要单独验证。

如果任务要统计前一天的数据，我会让报表服务接收一个明确的 `LocalDate`，让调度入口负责传入日期。以后补跑 1 月 1 日的报表，直接传 1 月 1 日，报表服务内部就不用再猜“昨天”是哪一天。

## 12. 记录程序耗时，和记录业务时间分开

排查日报慢的时候，我通常需要两条信息。日志里记下任务何时启动，方便和其他服务对照。测量本次查询用了多久，则在同一个 JVM 里取两次 `System.nanoTime()` 的差值。

```java
Instant startedAt = clock.instant();
long startNanos = System.nanoTime();
try {
    runQuery();
} finally {
    Duration elapsed = Duration.ofNanos(System.nanoTime() - startNanos);
    recordTiming(startedAt, elapsed);
}
```

`runQuery` 和 `recordTiming` 代表项目里的查询和记录方法。[最终实验的独立读取程序](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/orderintegration/Exp14ReaderMain.java) 同样用纳秒差值记录每次操作的耗时。原始的 `nanoTime()` 数值不写进订单时间字段，也不用来比较两台机器上的事件先后。

## 13. 做代码审查时，我会重点查这些写法

| 看到的代码 | 需要确认的问题 | 本文场景中的写法 |
|---|---|---|
| `LocalDateTime.now()` | 这是要记录事件时刻吗？ | `clock.instant()`，自产值按约定处理精度 |
| `LocalDate.now()`、`LocalDate.now(clock)` | “今天”按哪一个地区计算？ | `clock.instant().atZone(zone).toLocalDate()` |
| `ZoneId.systemDefault()`、`TimeZone.getDefault()` | 是否把运行环境当成了结算地区？ | 读取订单保存的业务时区 |
| `paidAt.toEpochMilli()` | 毫秒能区分截止前后两个样本吗？ | 保留微秒，直接比较 `Instant` |
| `now.isAfter(expiredAt)` | 恰好到期算不算？订单付过款吗？ | `paidAt == null && !now.isBefore(expiredAt)` |
| `DATE(paid_at)` | UTC 字段上的日期就是业务日吗？ | 按指定地区计算上下界，或查询已确定的结算日 |
| `start.plusSeconds(86400)` | 需要固定 24 小时，还是一个当地自然日？ | 自然日使用下一天的当地起点 |
| `Map<Instant, Order>` | 同一微秒能否产生多笔订单？ | 用订单 ID 标识，按时刻分组时保留列表 |

这些是代码审查的线索。诊断日志里读取 JVM 默认区有助于定位问题，结算逻辑里使用它则需要格外小心。判断依据是这段代码究竟在表达哪种时间。

<a id="demo"></a>

## 14. 完整示例：截止前 1 微秒和恰好到期 {#runnable-example}

把下面的代码保存为 `OrderTimeDemo.java`。它把实验里分散在订单对象和服务里的时间规则合并到一个文件中，专门复现开头的 O04 和 O06。只需要 JDK 21，无须连接数据库。为了方便单独运行，这里把未支付订单的结算日直接返回为 `null`，实验中的领域服务使用 `Optional`。

```java
import java.time.*;
import java.time.temporal.ChronoUnit;
import java.util.Objects;

public class OrderTimeDemo {
    record Order(String id, Instant createdAt, Instant expiredAt,
                 Instant paidAt, ZoneId businessTimeZone) {
        Order {
            Objects.requireNonNull(id);
            Objects.requireNonNull(businessTimeZone);
            if (!expiredAt.isAfter(createdAt)) {
                throw new IllegalArgumentException("Invalid deadline");
            }
            if (paidAt != null &&
                    (paidAt.isBefore(createdAt) || !paidAt.isBefore(expiredAt))) {
                throw new IllegalArgumentException("Outside payment window");
            }
        }

        static Order create(String id, Clock clock, ZoneId zone) {
            Instant t = clock.instant().truncatedTo(ChronoUnit.MICROS);
            return new Order(id, t, t.plus(Duration.ofMinutes(30)), null, zone);
        }

        Order pay(OffsetDateTime input) {
            if (paidAt != null) {
                throw new IllegalStateException("Already paid");
            }
            if (input == null || input.getNano() % 1_000 != 0) {
                throw new IllegalArgumentException("Invalid payment time");
            }
            return new Order(id, createdAt, expiredAt,
                    input.toInstant(), businessTimeZone);
        }

        boolean isExpired(Instant now) {
            return paidAt == null && !now.isBefore(expiredAt);
        }

        LocalDate settlementDate() {
            return paidAt == null ? null : paidAt.atZone(businessTimeZone).toLocalDate();
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-12-31T17:30:00.123456Z"), ZoneOffset.UTC);
        ZoneId zone = ZoneId.of("Asia/Shanghai");
        Instant deadline = Instant.parse("2026-12-31T18:00:00.123456Z");

        Order o04 = Order.create("O04", clock, zone)
                .pay(OffsetDateTime.parse("2026-12-31T18:00:00.123455Z"));
        Order o06 = Order.create("O06", clock, zone);
        check(o04.expiredAt().equals(deadline), "deadline");
        check(!o04.isExpired(deadline), "paid order");
        check(!o06.isExpired(deadline.minusNanos(1_000)), "too early");
        check(o06.isExpired(deadline), "unpaid at deadline");
        check(o06.settlementDate() == null, "unpaid settlement");

        OffsetDateTime atDeadline = deadline.atOffset(ZoneOffset.UTC);
        try {
            o06.pay(atDeadline);
            throw new AssertionError("Accepted payment at deadline");
        } catch (IllegalArgumentException expected) {
            check("Outside payment window".equals(expected.getMessage()), "wrong rejection");
        }

        LocalDate date = LocalDate.of(2027, 1, 1);
        check(date.equals(o04.settlementDate()), "settlement date");
        Instant start = date.atStartOfDay(zone).toInstant();
        Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
        check(start.equals(Instant.parse("2026-12-31T16:00:00Z")), "start");
        check(end.equals(Instant.parse("2027-01-01T16:00:00Z")), "end");
        check(!o04.paidAt().isBefore(start) && o04.paidAt().isBefore(end), "range");

        System.out.println("O04 paidAt = " + o04.paidAt());
        System.out.println("O04 settlementDate = " + o04.settlementDate());
        System.out.println("O06 expired at deadline = " + o06.isExpired(deadline));
        System.out.println("Shanghai day = [" + start + ", " + end + ")");
    }
}
```

在文件所在目录执行下面的命令。可以先用上海时区运行，再换成 UTC。

```bash
java -Duser.timezone=Asia/Shanghai OrderTimeDemo.java
```

```bash
java -Duser.timezone=UTC OrderTimeDemo.java
```

输出如下。示例里的检查会在结果不符合预期时抛出 `AssertionError`，不用额外加 `-ea`。

```text
O04 paidAt = 2026-12-31T18:00:00.123455Z
O04 settlementDate = 2027-01-01
O06 expired at deadline = true
Shanghai day = [2026-12-31T16:00:00Z, 2027-01-01T16:00:00Z)
```

如果想看这个测试能抓住什么错误，试着把 `isExpired` 里的 `!now.isBefore(expiredAt)` 改成 `now.isAfter(expiredAt)`。再运行一次，就会在 `unpaid at deadline` 这项检查上失败。只测“过期一分钟后”的场景，很难发现少掉的这个等号。

### 这次验证了哪些内容

整理本文时，我用 OpenJDK 21 分别在 UTC、上海、纽约、伦敦和加尔各答 5 种 JVM 默认时区下运行了单文件示例，输出一致。另用仓库的 [Order](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/lab/business/Order.java)、[OrderTimeService](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/lab/business/OrderTimeService.java)、[BusinessCalendar](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/lab/business/BusinessCalendar.java)、[TimeRange](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/lab/business/TimeRange.java) 和 [QueryBounds](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/orderquery/QueryBounds.java) 复查了 6 笔模拟订单的支付与结算、截止前后 3 个检查时刻、相邻查询区间、日月年边界及纽约夏令时样本。

这些检查只涉及 Java 时间逻辑。Spring 调度、HTTP、MyBatis 和 MySQL 的结果引用原实验报告，本文没有重跑整套集成实验。实际接入时，还需要按[配置篇的验收步骤](/lab-ai-practice/datetime-lab/configuration#verify)核对应用读写与数据库原值。

### 继续阅读

- [订单自动化测试](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/test/java/io/github/valuetodays/datetime/order/OrderContractTest.java)与[最终实验的独立预期](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/experiments/EXP-14-integrated-timezone-acceptance-expectations.md)列出了测试使用的输入和边界。
- [Java 时间边界实验](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-04-java-time-boundaries.md)记录了跨年、月末、闰年、夏令时和当地预约歧义的结果。
- [订单查询与业务统计实验](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-11-order-time-query-statistics.md)和[订单综合实验](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md)给出了实际查询、明细核对和错误对照。

下一篇《实验验证》会展开讲这些测试是怎样设计的，尤其是当不同环境给出完全相同的答案时，我们怎么知道它们没有一起算错。
