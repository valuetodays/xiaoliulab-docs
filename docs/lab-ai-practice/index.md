---
title: AI 实践
description: 记录小刘实验室借助 AI 开展的独立软件项目与技术实验，梳理从想法到实现的协作过程、技术取舍和可复现成果。
articleMeta: false
head:
  - - meta
    - name: keywords
      content: AI 实践,人机协作,独立软件开发,技术实验,小刘实验室
---

# AI 实践

如果没有 AI，有多少想法只会停留在想法阶段？

作为一名软件开发者，我经常会对一些技术、软件和系统的实现产生兴趣。有些属于自己熟悉的领域，有些则超出了过去的技术积累。

过去，即使有兴趣，也需要考虑学习成本、开发成本和能够投入的时间。许多想法最终并没有真正开始。

AI 的出现，让这种情况逐渐发生了变化。

我开始尝试开发一些独立的软件项目，也开始探索过去没有深入研究过的技术领域。其中有些项目，如果没有 AI 的参与，我可能根本不会启动。

这也是建立这个专题的原因。

## 不只是提高开发效率

对于已经确定的开发任务，AI 可以帮助编写代码、分析问题、生成测试和整理文档。

但对我来说，更值得关注的变化是：原本不会启动的事情，现在有机会真正开始了。

我不一定需要先掌握某个领域的全部知识，才开始第一次实践。可以先提出问题，与 AI 讨论，在实验中逐步理解原理，再通过实际结果检验自己的认识。

这个过程并不意味着所有事情都会变得简单，也不意味着 AI 生成的结果天然正确。

它只是降低了开始探索的门槛。

关于 AI 如何改变我的工作方式与个人生产力，此前已经在[《小刘实验室与 AI：一次个人生产力的实践》](/about-me/xiaoliulab-and-ai-personal-productivity)中作过记录。

这个专题则更关注实际开展了哪些事情，以及最终留下了什么成果。

## 当前实践

### PointGrain · 通用积分领域内核

一个采用 Java 25、Maven、SQLite 研发的通用积分领域核心库。

通过领域驱动设计、测试驱动开发、行为驱动开发和独立业务场景，探索如何将积分、营销活动、充值及邀请推广等业务规则转化为可执行、可验证的系统行为。

首期功能验收已完成，项目代码、设计文档、业务场景及自动化测试均已公开。

- [PointGrain：一次通用积分系统的研发实验](/lab-ai-practice/pointgrain/introduction)
- [一个积分系统需要考虑多少业务场景？](/lab-ai-practice/pointgrain/business-scenarios)

GitHub：[valuetodays/pointgrain](https://github.com/valuetodays/pointgrain)

### EnvShelf · 轻量级环境变量管理工具

一个采用 Go、Vue 和 SQLite 研发的轻量级、自托管环境变量管理工具，面向个人开发者及小型团队。

它关注的是不同部署环境下的配置管理：在 Web 界面维护项目及环境变量，在 CI/CD 或服务部署时通过 Access Token 下载对应的 `.env` 文件，再配合 Docker Compose 启动业务服务。

这次研发从实际使用场景出发，探索如何在保持软件简单、易于部署的同时，做好安全控制、性能验证和自动化测试，以及如何根据使用频率确定优化优先级，在工程质量与研发效率之间作出取舍。

首个正式发行版 [v0.0.2](https://github.com/valuetodays/envshelf/releases/tag/v0.0.2) 已发布，代码、设计文档、性能实验记录及 Docker 镜像均已公开。

- [EnvShelf：一次轻量级环境变量管理工具的研发实践](/lab-ai-practice/envshelf/introduction)
- [一个轻量级软件需要怎样的性能优化？—— EnvShelf 的性能研发实践](/lab-ai-practice/envshelf/performance-optimization)
- [当一次 CI 需要等待 95 分钟—— EnvShelf 的 CI 优化实践](/lab-ai-practice/envshelf/ci-optimization)

GitHub：[valuetodays/envshelf](https://github.com/valuetodays/envshelf)

### DateTime Lab · 日期与时间处理研究

日期与时间处理是后端开发中经常遇到的问题。实际项目应该怎么配置、怎么写代码，才能在运行环境的默认时区改变后，仍然得到正确且一致的业务结果？我用 DateTime Lab 研究这个问题。

我借助 AI 设计实验方案、编写实验代码、实现自动化验证、分析实验数据，并把经过验证的结果整理为《Java 后端日期与时间管理工程规范 V1.0》。研究目标由我确定，实验方案由我审查，实验也由我实际执行并确认结论。AI 降低了我作为个人开发者开展这类系统性技术研究的成本。

- [DateTime Lab：借助 AI 研究日期与时间处理问题](/lab-ai-practice/datetime-lab/introduction)

GitHub：[valuetodays/datetime-lab](https://github.com/valuetodays/datetime-lab)

## 这里会记录什么？

- 从一个想法到一个项目的过程。
- 对陌生技术领域的学习与探索。
- 研发过程中的方案选择与技术取舍。
- 实际遇到的问题、失败与修正。
- 可以复现的实验、代码和测试结果。
- 人与 AI 在实践过程中的协作方式。

这里不要求每一次探索都发展成一个成熟的软件产品。

有时，一个能够运行的程序就是成果；有时，弄清楚一个技术原理，验证或者否定一个假设，也可以成为一次完整的实验。

## 探索没有固定的技术边界

这些实践可能涉及软件工程、游戏开发、网络通信、底层技术，也可能延伸到其他感兴趣的领域。

AI 是开展这些实践的工具，而不是限定探索范围的条件。

对于每一次实践，我仍然希望遵循小刘实验室一贯的原则：

**探索 · 验证 · 迭代**

每一个第一次，都值得跑通。
