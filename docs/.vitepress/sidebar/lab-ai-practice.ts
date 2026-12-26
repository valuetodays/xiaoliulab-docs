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
    ],
  },
];
