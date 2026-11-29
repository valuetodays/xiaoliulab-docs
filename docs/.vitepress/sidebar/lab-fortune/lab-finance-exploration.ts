import type { DefaultTheme } from 'vitepress';

export const financeExplorationSidebar: DefaultTheme.SidebarItem[] = [
  {
    text: '探索金融',
    items: [
      { text: '金融实验首页', link: '/lab-fortune/' },
      { text: '探索金融首页', link: '/lab-fortune/lab-finance-exploration/' },
      { text: '为什么有探索金融？', link: '/lab-fortune/lab-finance-exploration/why-this-finance-exploration' },
      { text: '一个人的金融弯路', link: '/lab-fortune/lab-finance-exploration/my-financial-detours'},
      {
        text: '余额宝',
        collapsed: false,
        items: [
          { text: '为什么钱放在银行会有利息？', link: '/lab-fortune/lab-finance-exploration/01-yuebao/why-do-banks-pay-interest' },
          { text: '为什么把钱放进余额宝，不是把钱存进支付宝？', link: '/lab-fortune/lab-finance-exploration/01-yuebao/why-isnt-money-in-yuebao-stored-by-alipay' },
          { text: '为什么把钱放进余额宝后，它不会一直放在那里？', link: '/lab-fortune/lab-finance-exploration/01-yuebao/why-doesnt-money-in-yuebao-stay-there' },
          { text: '为什么余额宝里的金额经常变化？', link: '/lab-fortune/lab-finance-exploration/01-yuebao/why-does-the-amount-in-yuebao-change-every-day' },
          { text: '为什么余额宝会显示“七日年化”？', link: '/lab-fortune/lab-finance-exploration/01-yuebao/why-does-yuebao-show-seven-day-annualized-rate' },
          { text: '为什么余额宝里的钱能比较方便地转出？', link: '/lab-fortune/lab-finance-exploration/01-yuebao/why-can-money-in-yuebao-be-withdrawn-anytime' },
          { text: '为什么同时显示每万份收益和七日年化？', link: '/lab-fortune/lab-finance-exploration/01-yuebao/why-does-yuebao-show-both-ten-thousand-yield-and-seven-day-annualized-rate' },
        ],
      },
      {
        text: '金融认知起点',
        collapsed: false,
        items: [
          { text: '为什么我开始重新学习金钱？', link: '/lab-fortune/lab-finance-exploration/02-changing-how-i-think-about-money/why-did-i-start-learning-about-money' },
          { text: '为什么有些东西看起来很值钱，却不一定是资产？', link: '/lab-fortune/lab-finance-exploration/02-changing-how-i-think-about-money/why-are-some-expensive-things-not-assets' },
          { text: '从收入支出开始，理解现金流与净资产', link: '/lab-fortune/lab-finance-exploration/02-changing-how-i-think-about-money/understanding-wealth-from-income-expenses' },
          { text: '为什么账户余额增加，购买力却不一定同步增加？', link: '/lab-fortune/lab-finance-exploration/02-changing-how-i-think-about-money/why-saving-money-may-not-grow-wealth' },
          { text: '普通投资者为什么需要了解投资？', link: '/lab-fortune/lab-finance-exploration/02-changing-how-i-think-about-money/why-ordinary-investors-need-to-understand-investing' },
          { text: '投资收益到底来自哪里？', link: '/lab-fortune/lab-finance-exploration/02-changing-how-i-think-about-money/why-investment-generates-returns' },
          { text: '风险与收益：为什么高收益伴随高波动？', link: '/lab-fortune/lab-finance-exploration/02-changing-how-i-think-about-money/why-high-return-means-high-risk' },
        ],
      },
      {
        text: '投资工具',
        collapsed: false,
        items: [
          { text: '支付宝里的基金，到底是什么？', link: '/lab-fortune/lab-finance-exploration/03-investment-tools/what-are-funds-on-alipay' },
          { text: '从支付宝基金到 ETF', link: '/lab-fortune/lab-finance-exploration/03-investment-tools/from-alipay-fund-to-etf' },
          { text: '我在证券账户里买 ETF，钱到底去了哪里？', link: '/lab-fortune/lab-finance-exploration/03-investment-tools/where-does-my-money-go-when-i-buy-an-etf' },
          { text: 'ETF 的份额是怎么产生的？', link: '/lab-fortune/lab-finance-exploration/03-investment-tools/how-are-etf-shares-created' },
          { text: 'ETF 为什么会出现折价和溢价？', link: '/lab-fortune/lab-finance-exploration/03-investment-tools/why-etf-trades-at-premium-or-discount' },
          { text: '同样跟踪一个指数的 ETF，为什么还会有区别？', link: '/lab-fortune/lab-finance-exploration/03-investment-tools/why-etfs-tracking-the-same-index-differ' },
        ],
      },
      {
        text: '股票',
        collapsed: false,
        items: [
          { text: '从 ETF 到股票：我买一只股票时，究竟在看什么？', link: '/lab-fortune/lab-finance-exploration/04-stocks/from-etf-to-stock-what-i-look-at' },
          { text: '股票分红，真的是左手换右手吗？', link: '/lab-fortune/lab-finance-exploration/04-stocks/stock-dividends-left-hand-right-hand' },
          { text: '我准备融资买入招商银行，只验证一件事：分红能否覆盖利息？', link: '/lab-fortune/lab-finance-exploration/04-stocks/cmb-margin-dividend-spread-experiment' },
        ],
      },
      {
        text: '番外',
        collapsed: false,
        items: [
          { text: '证券账户里的闲钱怎么办？——国债逆回购', link: '/lab-fortune/lab-finance-exploration/extras/idle-cash-in-brokerage-account-treasury-reverse-repo' },
          { text: '融资账户里的闲钱怎么办？——场内货币基金', link: '/lab-fortune/lab-finance-exploration/extras/idle-cash-in-margin-account-huabao-tianyi' },
          { text: '当所有企业都想增长，消费者的钱从哪里来？', link: '/lab-fortune/lab-finance-exploration/extras/when-consumers-cut-spending' },
          { text: '从证券交易佣金改革到个人资产管理：对券商未来发展的思考', link: '/lab-fortune/lab-finance-exploration/extras/from-trading-commission-to-personal-asset-management' },
          { text: '期权交易：关于等待的再认识', link: '/lab-fortune/lab-finance-exploration/extras/option-trading-waiting' },
        ],
      },
    ],
  },
];
