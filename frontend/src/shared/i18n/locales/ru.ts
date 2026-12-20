export default {
  main: {
    title: 'AI-ассистент Polaid',
  },
  chats: {
    enterRequest: 'Введите запрос...',
    guestStorage: 'Гостевые чаты и файлы сохраняются только в этом браузере.',
    createChat: 'Новый чат',
    addToFavorite: 'Добавить чат в избранное',
    deleteFromFavorite: 'Удалить чат из избранного',
    deleteChat: 'Удалить чат',
    chatGroups: {
      favorite: '♡ Избранное',
      today: 'Сегодня',
      yesterday: 'Вчера',
      lastWeek: 'За последнюю неделю',
      lastMonth: 'За последний месяц',
      lastYear: 'За последний год',
      other: 'Ранее',
    },
  },
  auth: {
    title: 'Авторизация',
    login: 'Войти',
    register: 'Зарегистрироваться',
    logout: 'Выйти из аккаунта',
    notRequiredField: 'Необязательное поле',
    authForm: {
      title: 'Войти или зарегистрироваться',
      euz: 'Продолжить с помощью ЕУЗ',
      or: 'Или',
      fields: {
        email: {
          placeholder: 'Введите почту',
          error: 'Некорректный адрес почты',
        },
        password: {
          placeholder: 'Введите пароль',
          error: 'Введите пароль',
        },
      },
    },
    registrationForm: {
      title: 'Регистрация',
      fields: {
        lastName: {
          placeholder: 'Фамилия',
          error: 'Укажите фамилию',
        },
        firstName: {
          placeholder: 'Имя',
          error: 'Укажите имя',
        },
        middleName: {
          placeholder: 'Отчество',
        },
        group: {
          placeholder: 'Группа',
          error: 'Номер группы в неверном формате',
          description: '(формат 261-321)',
        },
        email: {
          placeholder: 'Введите почту',
          error: 'Некорректный адрес почты',
        },
        password: {
          placeholder: 'Введите пароль',
          error: 'Не короче 8 символов',
        },
      },
    },
  },
  fileTooLarge: 'Нельзя отправлять файлы размером больше 10 МБ',
  profile: {
    language: 'Язык',
    theme: 'Тема',
    notifications: 'Уведомления',
    languages: {
      ru: 'Русский (Русский)',
      en: 'Английский (English)',
      zh: 'Китайский (中文)',
    },
  },
};
