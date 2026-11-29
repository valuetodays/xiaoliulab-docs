import type { DefaultTheme } from 'vitepress';

export const lifeTopicsSidebar: DefaultTheme.SidebarItem[] = [
  {
    text: '人生课题',
    items: [
      {
        text: '生存基础',
        collapsed: false,
        items: [
          {
            text: '生存基础：健康与金钱',
            link: '/life-topics/survival/health-and-money',
          },
        ],
      },
      {
        text: '学习与成长',
        collapsed: false,
        items: [
          {
            text: '面向真实场景的最小充分英语表达：一次西湖问路经历的复盘',
            link: '/life-topics/growth/minimal-sufficient-english',
          },
        ],
      },
    ],
  },
];
