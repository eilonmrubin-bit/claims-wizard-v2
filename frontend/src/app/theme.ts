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
        // Descriptions, placeholders: at least 4.5:1 on every background of the app
        colorTextTertiary: '#A3AAB6',
        colorTextDescription: '#A3AAB6',
        colorTextPlaceholder: '#979EAB',
        colorBorder: '#555B66',
        colorBorderSecondary: '#3A3F48',
        colorError: '#FF8A80',
        colorWarning: '#FDB022',
        colorSuccess: '#B5BBC2',
        borderRadius: 6,
        fontFamily: 'var(--ui-font)', // the font chosen in Settings (PreferencesProvider)
      }
    : {
        colorPrimary: '#2F3437',
        colorLink: '#77601B',
        colorBgContainer: '#FFFFFF',
        colorBgElevated: '#FFFFFF',
        colorBgLayout: '#F3F4F6',
        colorText: '#1F1F1F',
        colorTextSecondary: '#5A6170',
        // Descriptions, placeholders: at least 4.5:1 on every background of the app
        colorTextTertiary: '#5A6170',
        colorTextDescription: '#5A6170',
        colorTextPlaceholder: '#686F7D',
        colorBorder: '#ABABAB',
        colorBorderSecondary: '#D0D5DD',
        colorError: '#C4320A',
        colorWarning: '#B54708',
        colorSuccess: '#4A5057',
        borderRadius: 6,
        fontFamily: 'var(--ui-font)', // the font chosen in Settings (PreferencesProvider)
      },
});
