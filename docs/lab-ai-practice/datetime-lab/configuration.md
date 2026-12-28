---
title: Java 后端日期与时间处理最佳实践——配置篇
description: 以 DateTime Lab 的跨年支付实验为例，给出 Spring Boot、Connector/J、HikariCP、Jackson 和 MyBatis 的时间配置，并通过连接状态、数据库原值和接口响应验证配置是否生效。
tags:
  - DateTime Lab
  - Java
  - Spring Boot
  - MySQL
  - MyBatis
  - 时区
  - AI 协作
core-principles:
  - boundary
  - reproducible
  - restraint
---

# Java 后端日期与时间处理最佳实践——配置篇

如果 JDBC 连接串里已经写了 `serverTimezone=UTC`，还需要做什么？

我的第一步是从应用的连接池里借出一条连接，查一下 `@@session.time_zone`。第二步是通过应用写入一笔时间已知的订单，再从独立的 MySQL 客户端查出来。只看配置文件，甚至只看应用自己读回的时间，都可能漏掉问题。

在 [DateTime Lab 的连接池实验](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-09-persistence-framework-time.md)中，我们故意让驱动按上海时间转换，而 MySQL 会话使用 `-05:00`。其中一组 `TIMESTAMP` 样本写入的时间点晚了 **13 个小时**，用原来的连接池读回来，看到的却还是最初传进去的时间。

这篇文章讲我会怎样配置一个 Spring Boot + MyBatis-Plus + MySQL 项目，以及怎样发现上面这种读写错误相互抵消的情况。

> **赶着接入项目？** 先看[时间相关 YAML](#yaml)、[建表语句](#ddl)和[字段映射](#mapping)，最后用[一笔模拟支付](#verify)验收。已有系统请先查清历史数据按什么时区写入，再调整连接参数。

## 1. 先约定一笔支付应该存成什么样

沿用[项目介绍](/lab-ai-practice/datetime-lab/introduction)里的跨年场景。2026 年 12 月做实验时，我们把测试时钟固定在跨年附近。下面使用的是 [EXP-12 的模拟支付请求](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-12-http-time-api.md)，结算按上海时间划分自然日。

```json
{"paidAt":"2027-01-01T01:45:00.654321+08:00"}
```

在推荐的 UTC `DATETIME(6)` 方案下，我希望沿着这笔支付依次看到以下结果。

| 检查位置 | 期望值 |
|---|---|
| HTTP 请求中的支付时间 | `2027-01-01T01:45:00.654321+08:00` |
| Java 领域对象中的 `Instant` | `2026-12-31T17:45:00.654321Z` |
| MySQL 的 `paid_at` | `2026-12-31 17:45:00.654321` |
| MySQL 的 `business_time_zone` | `Asia/Shanghai` |
| MySQL 的 `settlement_date` | `2027-01-01` |
| 重新查询订单，响应中的 `paidAt` | `2026-12-31T17:45:00.654321Z` |

**支付时间是 12 月 31 日，结算日期是 1 月 1 日，这条记录是对的。** 前者按 UTC 保存，后者按上海日历计算。如果直接用 `DATE(paid_at)` 填结算日期，这笔钱就会落到上一年。

## 2. 新项目的默认配置

这套配置面向采用 Spring Boot、Connector/J、MySQL 和 MyBatis（或 MyBatis-Plus）的新项目，前提是所有读写方都约定用 UTC `DATETIME(6)` 保存事件时刻。已有数据的项目应先核实历史字段的时区含义。

| 位置 | 我会怎么配 |
|---|---|
| 操作系统与容器 | 记录实际时区，核对系统时钟。订单综合实验固定 Linux 和 MySQL System 为 UTC |
| JVM | 业务代码显式指定地区，允许 JVM 默认时区随环境变化 |
| MySQL Global | 保留部署环境的设置，应用不执行 `SET GLOBAL` |
| Connector/J | 使用下文的 K3 参数，使驱动转换区和实际 Session 都采用 UTC |
| HikariCP | 在实际业务连接上检查状态，发现不匹配就阻止相关 SQL |
| Jackson | 事件时间用带偏移的字符串输入，响应返回 UTC 字符串 |
| MySQL 表 | 事件时间默认用 UTC `DATETIME(6)`，业务日期单独用 `DATE` |
| MyBatis | 对 UTC 事件列显式绑定 TypeHandler，读、写、查询条件使用同一种转换 |

这是 [DateTime Lab 工程规范 V1.0](https://github.com/valuetodays/datetime-lab/blob/main/docs/standards/README.md) 为普通新业务选定的默认方案。实验中 `TIMESTAMP(6)`、UTC `DATETIME(6)` 和 `BIGINT` 微秒三种方案都通过了指定场景的验证。选 UTC `DATETIME(6)` 主要考虑日期范围和人工查库时的可读性，实验没有对三者做性能排名。

接入后可以先做一次[最小验收](#configuration-acceptance)：在业务连接上确认 Session 时区为 UTC，再写入第 1 节的样本，核对数据库原值和重新查询时的 API 响应。

## 3. 操作系统和 Docker 的时区需要改吗？

如果只是为了让上海的日报算对，我不会先去改宿主机的时区。日报按哪里的一天统计，由订单的业务规则决定。把容器改成上海时间，可能暂时掩盖了代码对默认时区的依赖，下一次换环境又会遇到同样的问题。

这里要区分两组实验。[MySQL 原生实验](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-06-mysql-native-time.md)改变过数据库实例的系统时区。[最终订单实验](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md)固定了 Linux 和 MySQL System 为 UTC，变化的是 JVM 默认时区和 MySQL Global 时区。后者没有覆盖任意宿主机、容器和数据库系统时区的组合。

还有一种“时间不准”与时区无关。如果机器本身慢了几分钟，应用取到的当前时间也会偏。需要单独检查系统时钟同步，修改时区不会消除这几分钟的误差。

## 4. JVM 必须加 `-Duser.timezone=UTC` 吗？

在已经验证的订单场景里，可以不加。运维统一使用 UTC 也可以。上线前我更关心两件事。

- 服务运行时，JVM 的默认时区究竟是什么？
- 把这个默认值换掉，同一笔订单的支付时刻和结算日期还对不对？

我会在启动诊断中记录 `ZoneId.systemDefault()`，业务计算则显式使用订单所属的 `ZoneId`。这两处用途要分开。

实验对同一套逻辑分别启动了使用 `UTC`、`Asia/Shanghai`、`America/New_York`、`Europe/London`、`Asia/Kolkata` 的独立 JVM。在自己的测试环境，可以先选差异明显的两组，用同一份测试数据分别启动应用。

```bash
java -Duser.timezone=UTC -jar app.jar
```

```bash
java -Duser.timezone=Asia/Shanghai -jar app.jar
```

把 `app.jar` 换成实际文件，先停止第一组再启动第二组。两组都核对第 1 节的固定预期。只比较两次输出是否相同，仍可能漏掉两边都算错的情况。

## 5. MySQL 需要改全局时区吗？

在共享数据库里，我只让应用管理自己的连接。排查问题时，我会先分清三个值。

| 变量 | 它回答的问题 |
|---|---|
| `@@system_time_zone` | MySQL 实例启动时识别到的系统时区是什么？ |
| `@@global.time_zone` | 普通新连接默认继承什么设置？ |
| `@@session.time_zone` | 当前这条连接实际按什么时区工作？ |

[跨应用实验](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-13-cross-environment.md)里，MySQL Global 改成了 `-05:00`，新开的普通连接继承了这个值。原先应用持有的连接仍按自己的 Session 设置工作。按 K3 重建应用连接后，新的 Session 又回到了 `+00:00`。

所以，看到 Global 是 `+08:00`，我会继续核对应用连接。反过来，即使 Global 已经是 UTC，也不能就此判断连接池里的每条连接都正确。

<a id="yaml"></a>

## 6. Spring Boot 的 application.yml 怎么写？

下面是一套放在一起的时间相关配置，适用于由 Spring Boot 自动配置单数据源、使用 MyBatis-Plus 的项目。把它合并到已有配置中，保留项目自己的连接安全、超时、容量和事务设置。请按实际环境替换数据库地址及库名，并提供账号密码环境变量。

```yaml
spring:
  datasource:
    url: "jdbc:mysql://db.example:3306/app?connectionTimeZone=UTC&forceConnectionTimeZoneToSession=true&preserveInstants=true&sendFractionalSeconds=true&useServerPrepStmts=false&autoReconnect=false"
    username: "${DB_USERNAME}"
    password: "${DB_PASSWORD}"
  jackson:
    time-zone: UTC
    serialization:
      write-dates-as-timestamps: false

mybatis-plus:
  mapper-locations: "classpath*:/mapper/**/*.xml"
```

这里把实验中的配置换成了便于接入现有项目的写法。

- 数据源 URL 来自 [STD-04](https://github.com/valuetodays/datetime-lab/blob/main/docs/standards/STD-04-jdbc-session.md)。实验源码在 [Evidence.props("K3")](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/persistence/Evidence.java) 里设置驱动属性，再由 [Exp13Main](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/ordercross/Exp13Main.java) 交给 HikariCP。YAML 把同一组时间及协议参数写进了 URL。
- Jackson 的两项设置在实验的 Spring Boot 启动代码里都有。Mapper 路径沿用 [EXP-12 的写法](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/orderapi/OrderApiMain.java)。如果项目已有 XML 扫描路径，保留原路径并确认能加载对应文件即可。
- 如果代码自行创建 `DataSource`，请在创建它的地方核对最终传给驱动的属性。多数据源项目需要逐个检查。不要在 URL、连接池属性和自定义代码中分别写入互相冲突的值。

**单独复制这段 YAML 还差两步。** 它没规定 `DATETIME` 中的数字代表哪个时区，也没规定接口收到缺少偏移量的字符串时怎么办。这两件事分别由字段映射和接口解析负责。

## 7. JDBC URL 里的六个参数分别做什么？

K3 是实验给一组 JDBC 参数起的编号。下面前三项确定时间转换方式，后三项保留实验使用的精度、预处理协议和重连行为。

| 参数 | 取值 | 在这套方案中的作用 |
|---|---|---|
| `connectionTimeZone` | `UTC` | 驱动在需要进行时间点转换时使用 UTC |
| `forceConnectionTimeZoneToSession` | `true` | 建立连接时让驱动把相应时区设到 MySQL Session |
| `preserveInstants` | `true` | 在适用的时间点类型转换中尽量保持同一时刻，例如写入 `TIMESTAMP` |
| `sendFractionalSeconds` | `true` | 让驱动发送小数秒，目标列和 Java 映射也要支持微秒 |
| `useServerPrepStmts` | `false` | 沿用实验的客户端预处理语句路径 |
| `autoReconnect` | `false` | 关闭驱动自动重连，让连接失效和重建过程可以被检查 |

回到开头的问题。按 [Connector/J 的参数说明](https://dev.mysql.com/doc/connector-j/en/connector-j-connp-props-datetime-types-processing.html)，旧参数 `serverTimezone` 是 `connectionTimeZone` 的别名。单写它只指定了驱动一侧的设置，不能据此推断 MySQL 会话已经切到 UTC。

同样，`preserveInstants=true` 也不会给 `DATETIME` 自动补上 UTC 语义。第 11 节的映射代码负责这一步。

切换 Session 时区前，还要搜一遍已有 SQL 里的 `NOW()`、`CURDATE()` 以及依赖它们的默认值和报表。如果原来用的是当地日期，切换后请专门核对跨日样本。改成服务端预处理、换驱动版本或改用其他连接方式时，也要在对应环境重新验证。

## 8. HikariCP 要额外加初始化 SQL 吗？

这套方案由驱动在建连时设置 Session。实验没有再用 `connection-init-sql` 补一遍 `SET time_zone`。更值得防的是连接建好以后，有代码在同一条物理连接上执行了 `SET SESSION time_zone`，随后又把它还给连接池。

在 [EXP-09](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-09-persistence-framework-time.md) 中，我们给连接做了标记。提交事务、关闭逻辑连接，再次借到相同连接 ID 时，标记和改过的会话时区都还在。初始化时执行一次 SQL，管不到这次复用。

我会在项目里落实下面三步。

1. 在即将执行业务 SQL 的连接上核对驱动和 Session。使用 Spring 事务时，检查与 Mapper 操作必须落在同一条事务绑定的物理连接上。
2. 发现不匹配就中止相关操作，回滚事务。隔离或淘汰有问题的物理连接，不能仅调用一次逻辑连接的 `close()` 就当作已经修复。
3. 验证新连接的 ID 和时区。是否重试原请求，由业务的幂等策略决定。

[EXP-13](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-13-cross-environment.md) 做过一次实际验证。应用 B 的连接 377 被改成了 `+05:30`，三次业务请求都被应用拦截，没有执行业务 SQL。另一个应用 A 仍能正常支付和查询。B 重建连接后，ID 变为 412，Session 恢复到 `+00:00`。

这里的拦截来自实验项目写的 [Exp13SessionGuard](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/ordercross/Exp13SessionGuard.java)。要实现同样的防护，需要在项目里接入检查逻辑。实验还把单个应用的连接池上限设为 1，便于稳定复用同一条连接。本文的 YAML 没有照搬池大小、存活时间等实验参数。

## 9. Jackson 设置 UTC 后，接口还要做什么？

第 6 节的两项 Jackson 设置管理默认时区和日期的输出形式。对于支付时间，我还要明确三条规则。

- 请求传 JSON 字符串，携带 `Z` 或明确的偏移量。Java 用 `OffsetDateTime` 接收。
- 业务层转成 `Instant`，先检查精度，再读写订单。
- 查询响应使用 `Instant` 表示支付时刻，用 `LocalDate` 表示结算日期。

下面是实验中的 [PaymentRequest](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/orderapi/PaymentRequest.java)，调整了包名和排版。把解析器放在字段上，校验范围就限定在这项输入。

```java
package com.example.api;

import java.io.IOException;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonDeserializer;
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

public record PaymentRequest(
        @JsonDeserialize(using = PaymentRequest.OffsetText.class)
        OffsetDateTime paidAt) {

    public static final class OffsetText extends JsonDeserializer<OffsetDateTime> {
        @Override
        public OffsetDateTime deserialize(JsonParser parser, DeserializationContext context) throws IOException {
            if (!parser.hasToken(JsonToken.VALUE_STRING)) {
                return (OffsetDateTime) context.handleUnexpectedToken(OffsetDateTime.class, parser);
            }
            String value = parser.getText();
            try {
                return OffsetDateTime.parse(value);
            } catch (DateTimeParseException ex) {
                throw context.weirdStringException(value, OffsetDateTime.class, "explicit ISO offset required");
            }
        }
    }
}
```

[支付服务](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/orderapi/Exp12OrderService.java) 还检查了空值和微秒精度，下面保留了关键判断。

```java
if (parsed == null) {
    throw new IllegalArgumentException("paidAt is required");
}
Instant payment = parsed.toInstant();
if (payment.getNano() % 1_000 != 0) {
    throw new IllegalArgumentException("PRECISION_UNSUPPORTED");
}
```

[EXP-12](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-12-http-time-api.md) 实测了两类错误。缺少偏移量时，Jackson 绑定失败，接口返回 HTTP 400。带有无法用微秒精确表达的小数秒时，业务层拒绝并回滚，也返回 HTTP 400。两种请求都没有执行订单 SQL。接入自己的项目时，记得把参数异常映射到约定的 HTTP 状态码。

这里验证的是时间值能否精确到微秒。例如 `.123456789` 无法保留，`.123456000` 却能通过上面的取模判断。如果接口还规定原始文本最多只能有六位小数，就要在解析之前额外校验文本长度。

<a id="ddl"></a>

## 10. MySQL 表和字段怎么建？

这是 [EXP-12 订单表](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/sql/exp12-schema.sql) 中使用 `DATETIME(6)` 的那一张，最终订单实验也复用了它。

```sql
CREATE TABLE exp12_order_dt (
  order_id VARCHAR(128) PRIMARY KEY,
  created_at DATETIME(6) NOT NULL,
  expired_at DATETIME(6) NOT NULL,
  paid_at DATETIME(6) NULL DEFAULT NULL,
  settlement_date DATE NULL DEFAULT NULL,
  business_time_zone VARCHAR(64) NOT NULL
) ENGINE=InnoDB;
```

这张表的三个时间列都按 UTC 解释，`expired_at` 表示预定的截止时刻。未付款时，`paid_at` 和 `settlement_date` 都保留为 `NULL`。订单上保留 `business_time_zone`，便于后续按这笔订单约定的地区核对结算日期。

建表时我会把“UTC、微秒”写进列注释或数据字典。看到 `DATETIME(6)`，只能判断它能存到微秒，无法从列类型推断历史写入方用的是 UTC 还是当地时间。

如果是旧表，我会先找一笔有渠道原始支付时间的订单，对照数据库原值、接口返回值和结算单。再查谁在填时间，包括应用代码、MyBatis-Plus 自动填充、数据库 `DEFAULT` 和 `ON UPDATE`。来源和语义确认前，先别对整列统一加减 8 小时。

<a id="mapping"></a>

## 11. MyBatis 和 MyBatis-Plus 怎么映射？

### 11.1 让 UTC 的读写规则落在一个地方

对 `Instant` 和 UTC `DATETIME(6)` 这一对类型，实验用 [Handlers.UtcDatetime](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/persistence/Handlers.java) 完成两个方向的转换。

写入时，先按 UTC 把 `Instant` 展开成 `LocalDateTime`，再调用 `setObject`。读取时，要求 JDBC 返回 `LocalDateTime`，再按 UTC 还原成 `Instant`。两次转换都显式给出 UTC。

下面把 [STD-07 的参考实现](https://github.com/valuetodays/datetime-lab/blob/main/docs/standards/STD-07-persistence-mapping.md) 整理成独立的 `UtcInstantTypeHandler.java`。它使用相同的转换方法，并在写入时增加精度检查。放入项目时请同步替换 Java 和 XML 里的包名。

```java
package com.example.time;

import java.sql.*;
import java.time.*;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public final class UtcInstantTypeHandler
        extends BaseTypeHandler<Instant> {
    @Override
    public void setNonNullParameter(PreparedStatement ps, int i,
            Instant value, JdbcType jdbcType) throws SQLException {
        if (value.getNano() % 1_000 != 0) {
            throw new SQLException("sub-microsecond instant");
        }
        ps.setObject(i, LocalDateTime.ofInstant(value, ZoneOffset.UTC));
    }

    private static Instant decode(LocalDateTime value) {
        return value == null ? null : value.toInstant(ZoneOffset.UTC);
    }

    @Override
    public Instant getNullableResult(ResultSet rs, String name)
            throws SQLException {
        return decode(rs.getObject(name, LocalDateTime.class));
    }

    @Override
    public Instant getNullableResult(ResultSet rs, int index)
            throws SQLException {
        return decode(rs.getObject(index, LocalDateTime.class));
    }

    @Override
    public Instant getNullableResult(CallableStatement cs, int index)
            throws SQLException {
        return decode(cs.getObject(index, LocalDateTime.class));
    }
}
```

### 11.2 参数绑定和结果映射要一起改

下面摘出支付更新和读取的关键映射，字段名沿用实验表。示例假定 Mapper 的更新方法接收一个 `OrderRow` 对象，查询方法用 `@Param("id")` 传入订单号。其中 `paidAt` 为 `Instant`，`settlementDate` 为 `LocalDate`。把片段放到对应 Mapper 的 XML 内。

```xml
<resultMap id="paymentRow" type="com.example.order.OrderRow">
    <id column="order_id" property="id"/>
    <result column="paid_at" property="paidAt"
            javaType="java.time.Instant" jdbcType="TIMESTAMP"
            typeHandler="com.example.time.UtcInstantTypeHandler"/>
    <result column="settlement_date" property="settlementDate"
            javaType="java.time.LocalDate" jdbcType="DATE"
            typeHandler="org.apache.ibatis.type.LocalDateTypeHandler"/>
</resultMap>

<update id="markPaid">
    UPDATE exp12_order_dt
       SET paid_at = #{paidAt,jdbcType=TIMESTAMP,typeHandler=com.example.time.UtcInstantTypeHandler},
           settlement_date = #{settlementDate,jdbcType=DATE,typeHandler=org.apache.ibatis.type.LocalDateTypeHandler}
     WHERE order_id = #{id} AND paid_at IS NULL
</update>

<select id="findPayment" resultMap="paymentRow">
    SELECT order_id, paid_at, settlement_date
      FROM exp12_order_dt
     WHERE order_id = #{id}
</select>
```

物理列明明是 `DATETIME(6)`，为什么 XML 里却写 `jdbcType=TIMESTAMP`？这里填的是 JDBC 类型标记，实际 MySQL 列仍按建表语句定义。具体转换由指定的 Handler 完成。

还要查一处容易遗漏的地方。按支付时间筛选订单时，起止参数也要经过同一个 Handler。

```xml
AND paid_at &gt;= #{start,jdbcType=TIMESTAMP,typeHandler=com.example.time.UtcInstantTypeHandler}
AND paid_at &lt;  #{end,jdbcType=TIMESTAMP,typeHandler=com.example.time.UtcInstantTypeHandler}
```

在自己的项目里，给 `created_at`、`expired_at` 的写入和读取也补齐相同规则。完整的实验 SQL 可以对照 [Exp12OrderMapper.xml](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/resources/mapper/exp12/Exp12OrderMapper.xml) 和 [Exp14QueryMapper.xml](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/resources/exp14/Exp14QueryMapper.xml)。示例只演示绑定方式，支付状态、过期判断与幂等处理仍由业务层负责。

### 11.3 用 MyBatis-Plus 的项目还要查 Wrapper

使用生成的实体映射时，可以按 [STD-07](https://github.com/valuetodays/datetime-lab/blob/main/docs/standards/STD-07-persistence-mapping.md) 在实体上指定字段处理器。下面只展示相关字段。

```java
@TableName(value = "exp12_order_dt", autoResultMap = true)
public class OrderEntity {
    @TableField(value = "paid_at", jdbcType = JdbcType.TIMESTAMP,
                typeHandler = UtcInstantTypeHandler.class)
    private Instant paidAt;
}
```

[EXP-09 的 Wrapper 对照](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-09-persistence-framework-time.md) 中，有一条普通 `eq` 路径没有沿用字段级 Handler，查到 0 行，显式指定映射后查到 1 行。这个结果提醒我，要拿已知记录分别跑一遍项目实际使用的 BaseMapper、Wrapper、自定义 XML 和批量操作。

如果同一个项目同时存在 `TIMESTAMP`、UTC `DATETIME`、`BIGINT` 微秒三种列，优先按字段指定映射。不要给所有 `Instant` 全局套上只适合 UTC `DATETIME` 的处理器。

<a id="verify"></a>

## 12. 怎么确认配置真正生效了？ {#configuration-acceptance}

### 第一步，在业务连接上看 MySQL 的实际状态

下面的 SQL 来自实验的连接检查逻辑。用应用执行一次，记录连接 ID。如果是在数据库管理工具里执行，看到的是管理工具自己的 Session。

```sql
SELECT CONNECTION_ID()     AS connection_id,
       @@server_uuid       AS server_uuid,
       @@system_time_zone  AS system_zone,
       @@global.time_zone  AS global_zone,
       @@session.time_zone AS session_zone,
       @@session.sql_mode  AS sql_mode;
```

在最终订单实验里，Global 分别为 `+00:00`、`+08:00`、`-05:00`，应用的 Session 都是 `+00:00`。实验还记录了 SQL Mode，启用了严格模式，未启用 `TIME_TRUNCATE_FRACTIONAL`。完整清单见 [STD-04](https://github.com/valuetodays/datetime-lab/blob/main/docs/standards/STD-04-jdbc-session.md)。不要靠数据库自动舍入或截断来替代输入校验。

### 第二步，在同一条连接上核对 JDBC 驱动

上一条 SQL 看不到驱动内部使用的转换区。实验的 [Evidence.state](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/order-lab/src/main/java/io/github/valuetodays/datetime/persistence/Evidence.java) 会对同一条 JDBC 连接做进一步检查。下面是方便在集成测试里定位问题的节选，`connection` 指刚才执行 SQL 的那个连接。

```java
var driver = connection.unwrap(com.mysql.cj.jdbc.ConnectionImpl.class);
var properties = driver.getPropertySet();
var zone = driver.getSession().getServerSession().getSessionTimeZone();

System.out.println(zone.getID());
System.out.println(properties.getStringProperty(
        com.mysql.cj.conf.PropertyKey.connectionTimeZone).getValue());
System.out.println(properties.getBooleanProperty(
        com.mysql.cj.conf.PropertyKey.forceConnectionTimeZoneToSession).getValue());
System.out.println(properties.getBooleanProperty(
        com.mysql.cj.conf.PropertyKey.preserveInstants).getValue());
```

最终实验中，驱动缓存的时区是 UTC，后三项依次为 `UTC`、`true`、`true`。这些诊断方法依赖特定版本的 Connector/J，在项目里使用时需要让编译阶段能访问驱动类。完整检查还涉及版本、小数秒和预处理协议。仅打印上面几个值不会自动拦截错误连接。

为什么要两边都查？[最终实验的 NEG02 反例](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md) 把一条连接的 Session 改成了 `-05:00`，驱动仍按 UTC 工作。正常检查当场拒绝了这条连接。我们又用专门的隔离程序绕开检查，向 `TIMESTAMP(6)` 列写入，实际时间点偏后 5 小时。偏移后的支付时刻仍在上海的同一天里，日报依然能查到这笔支付。只核对笔数就会漏掉这个错误。

### 第三步，用一笔已知订单核对接口和数据库

在隔离测试环境中，固定订单创建时刻为 `2026-12-31T17:30:00.123456Z`，有效期 30 分钟，业务区为 `Asia/Shanghai`。通过项目自己的下单、支付接口写入第 1 节的样本。这里的固定时钟仅用于复现。正常服务取当前时间时，工程规范推荐注入 [Clock.systemUTC()](https://github.com/valuetodays/datetime-lab/blob/main/docs/standards/STD-02-clock-and-zone.md)。

提交事务后，另开一个 MySQL 客户端，查出实际订单。下面的 `<测试订单ID>` 替换为刚创建的订单 ID。不要在业务连接池里修改 Session 来做这个对照。

```sql
SET SESSION time_zone = '+00:00';
SELECT order_id, paid_at, settlement_date, business_time_zone
FROM exp12_order_dt WHERE order_id = '<测试订单ID>';

SET SESSION time_zone = '+08:00';
SELECT order_id, paid_at, settlement_date, business_time_zone
FROM exp12_order_dt WHERE order_id = '<测试订单ID>';
```

这两条查询只检查 `DATETIME(6)` 表。下表是 [EXP-12](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-12-http-time-api.md) 分别读取三张实验表的实测结果，方便使用其他存储方案的项目对照。

| 支付时间的存储方式 | 客户端 Session 为 `+00:00` | 客户端 Session 为 `+08:00` |
|---|---|---|
| `DATETIME(6)`，约定 UTC | `2026-12-31 17:45:00.654321` | `2026-12-31 17:45:00.654321` |
| `TIMESTAMP(6)` | `2026-12-31 17:45:00.654321` | `2027-01-01 01:45:00.654321` |
| `BIGINT`，单位为微秒 | `1798739100654321` | `1798739100654321` |

三种方案的结算日期都是 `2027-01-01`。看到 `TIMESTAMP` 的显示值变化 8 小时，先核对客户端的时区。看到 `DATETIME` 的显示值完全一样，也得把它和已知的 UTC 值比一遍。

最后，重新发起一次查询订单的 HTTP 请求，确认它实际从数据库读取。只看下面两个响应字段就能做第一轮核对。

```json
{
  "paidAt": "2026-12-31T17:45:00.654321Z",
  "settlementDate": "2027-01-01"
}
```

### 第四步，换一个环境读，再试一次错误输入

保留已写入的数据，更换 JVM 默认时区后重新启动应用，再查同一笔订单。支付时刻、微秒部分、结算日期都应与第 1 节相符。再用新的未支付订单分别检查缺偏移量和超微秒精度的请求，确认失败后订单状态没有改变。

这套检查适合作为项目接入时的起点。完整订单实验覆盖 5 种 JVM 默认时区、3 种 MySQL Global 和 3 种存储方案，共 45 种组合。这里的单笔核对只覆盖其中一小部分。

## 13. 提交配置前，我会再检查这几项

做这次配置审查时，可以沿着同一个字段，从接口一直查到数据库，再反向查回来。

- [ ] **数据源**：应用实际使用的连接已加载六项参数。读库、写库和其他数据源分别检查过。
- [ ] **连接池**：新建、复用和重建后，驱动与实际 Session 都符合约定。发生失配时，相关业务 SQL 会被阻止。
- [ ] **接口**：有偏移量的时间能正确处理，缺偏移量和无法保留的精度会被拒绝。
- [ ] **表结构**：事件列能保留微秒，业务日期和地区单独保存，未支付时允许相关字段为 `NULL`。
- [ ] **映射**：插入、更新、查询结果、范围条件及实际使用的 Wrapper 均核对过。
- [ ] **独立复查**：应用读回值、独立客户端查到的值、换时区后的响应都与事先写下的预期相符。

如果只能先做一项，我会选最后一项。开头那笔偏了 13 小时的记录，只有跳出原来的读写路径，才能看清数据库里到底存了什么。

---

**实验范围与资料。** 本文引用的[最终订单实验](https://github.com/valuetodays/datetime-lab/blob/e95de41ffd9b9887f3e921abac49aaf891782e52/docs/reports/RPT-14-integrated-timezone-acceptance.md)使用 Ubuntu 24.04.4、JDK 25.0.2、Spring Boot 3.5.16、Jackson 2.21.4、MyBatis 和 MyBatis-Plus 3.5.19、HikariCP 6.3.3、Connector/J 26.10.0、MySQL 8.4.11。原始实验通过 Java 装配数据源，本文提供了对应的 YAML 和简化映射示例。迁入其他项目后，请按实际依赖、数据库配置和业务路径验证。完整检查项见[工程验收清单](https://github.com/valuetodays/datetime-lab/blob/main/docs/standards/STD-10-verification.md)。

下一篇《编码实践》继续用这笔订单，讨论如何取当前时间、判断 30 分钟的支付期限，以及如何计算上海自然日的查询边界。
