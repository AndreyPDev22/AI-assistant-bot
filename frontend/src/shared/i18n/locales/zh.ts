export default {
  main: {
    title: 'Polaid AI 助手',
  },
  chats: {
    enterRequest: '请输入您的请求...',
    guestStorage: '访客聊天记录和文件仅保存在此浏览器中。',
    createChat: '新聊天',
    addToFavorite: '将聊天添加到收藏夹',
    deleteFromFavorite: '从收藏夹中移除聊天',
    deleteChat: '删除聊天',
    chatGroups: {
      favorite: '♡ 收藏夹',
      today: '今天',
      yesterday: '昨天',
      lastWeek: '过去一周',
      lastMonth: '过去一个月',
      lastYear: '过去一年',
      other: '更早',
    },
  },
  auth: {
    title: '授权',
    login: '登录',
    register: '注册',
    logout: '退出账户',
    notRequiredField: '选填字段',
    authForm: {
      title: '登录或注册',
      euz: '继续使用EEU',
      or: '或者',
      fields: {
        email: {
          placeholder: '请输入邮箱',
          error: '邮箱地址无效',
        },
        password: {
          placeholder: '请输入密码',
          error: '请输入密码',
        },
      },
    },
    registrationForm: {
      title: '注册',
      fields: {
        lastName: {
          placeholder: '姓氏',
          error: '请输入姓氏',
        },
        firstName: {
          placeholder: '名字',
          error: '请输入名字',
        },
        middleName: {
          placeholder: '中间名',
        },
        group: {
          placeholder: '班级编号',
          error: '班级编号格式不正确',
          description: '（格式：261-321）',
        },
        email: {
          placeholder: '请输入邮箱',
          error: '邮箱地址无效',
        },
        password: {
          placeholder: '请输入密码',
          error: '密码至少需要 8 个字符',
        },
      },
    },
  },
  fileTooLarge: '不能上传超过 10 MB 的文件。',
  profile: {
    language: '语言',
    theme: '主题',
    notifications: '通知',
    languages: {
      ru: '俄语 (Русский)',
      en: '英语 (English)',
      zh: '中文 (中文)',
    },
  },
};
