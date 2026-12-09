import { theme } from 'antd';

// Word-style theme
export type ColorMode = 'light' | 'dark';

export const buildTheme = (mode: ColorMode) => ({
  algorithm: mode === 'dark' ? theme.darkAlgorithm : theme.defaultAlgorithm,
  token: mode === 'dark'
    ? {
        colorPrimary: '#C9A44C',
        colorLink: '#D4B25E',
        colorBgContainer: '#1F2228',
        colorBgElevated: '#262A31',
        colorBgLayout: '#16181D',
        colorText: '#E6E8EB',
        colorTextSecondary: '#A3AAB6',
        colorBorder: '#555B66',
        colorBorderSecondary: '#3A3F48',
        colorError: '#F97066',
        colorWarning: '#FDB022',
        colorSuccess: '#32D583',
        borderRadius: 6,
        fontFamily: "'Shekel Sign', 'Frank Ruhl Libre', 'David', 'Times New Roman', serif",
      }
    : {
        colorPrimary: '#2F3437',
        colorLink: '#8A6D24',
        colorBgContainer: '#FFFFFF',
        colorBgElevated: '#FFFFFF',
        colorBgLayout: '#F3F4F6',
        colorText: '#1F1F1F',
        colorTextSecondary: '#5A6170',
        colorBorder: '#ABABAB',
        colorBorderSecondary: '#D0D5DD',
        colorError: '#C4320A',
        colorWarning: '#B54708',
        colorSuccess: '#039855',
        borderRadius: 6,
        fontFamily: "'Shekel Sign', 'Frank Ruhl Libre', 'David', 'Times New Roman', serif",
      },
});
