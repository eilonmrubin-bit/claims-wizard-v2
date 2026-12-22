/**
 * Theme for Ant Design's static popups (message, notification, Modal.confirm).
 * They render outside the app's ConfigProvider, so without this they use Ant Design's
 * default look: white in dark mode and without the app's font. holderRender wraps them
 * in the same provider as the app (same CSS-variable key), so the dark variables that
 * AntdDarkVars copies under html[data-theme='dark'] apply to them too.
 */
import { useLayoutEffect } from 'react';
import { ConfigProvider } from 'antd';
import type { ThemeConfig } from 'antd';
import heIL from 'antd/locale/he_IL';

export function useStaticPopupTheme(theme: ThemeConfig) {
  useLayoutEffect(() => {
    ConfigProvider.config({
      holderRender: (children) => (
        <ConfigProvider direction="rtl" locale={heIL} theme={theme} modal={{ centered: true }}>
          {children}
        </ConfigProvider>
      ),
    });
  }, [theme]);
}
