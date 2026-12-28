import type { DefaultTheme } from 'vitepress';

export const labAiPracticeSidebar: DefaultTheme.SidebarItem[] = [
  {
    text: 'AI 实践',
    items: [
      { text: '专题首页', link: '/lab-ai-practice/' },
      {
        text: 'PointGrain',
        collapsed: false,
        items: [
          { text: '项目介绍', link: '/lab-ai-practice/pointgrain/introduction' },
          { text: '业务场景清单', link: '/lab-ai-practice/pointgrain/business-scenarios' },
        ],
      },
      {
        text: 'EnvShelf',
        collapsed: false,
        items: [
          { text: '项目介绍', link: '/lab-ai-practice/envshelf/introduction' },
          { text: '性能优化', link: '/lab-ai-practice/envshelf/performance-optimization' },
          { text: 'CI 优化', link: '/lab-ai-practice/envshelf/ci-optimization' },
        ],
      },
      {
        text: 'DateTime Lab',
        collapsed: false,
        items: [
          { text: '项目介绍', link: '/lab-ai-practice/datetime-lab/introduction' },
          { text: '配置实践', link: '/lab-ai-practice/datetime-lab/configuration' },
          { text: '编码实践', link: '/lab-ai-practice/datetime-lab/coding' },
          { text: '实验验证', link: '/lab-ai-practice/datetime-lab/experiments' },
        ],
      },
    ],
  },
];
