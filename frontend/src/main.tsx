import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
import './dayjsSetup';
import App from './App.tsx';
import { PreferencesProvider } from './components/PreferencesProvider';
import ErrorBoundary from './app/ErrorBoundary';
import { message } from 'antd';

// One pop-up message at a time: a new one replaces the previous instead of stacking
message.config({ maxCount: 1, top: 56 });

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <PreferencesProvider>
      <ErrorBoundary>
        <App />
      </ErrorBoundary>
    </PreferencesProvider>
  </StrictMode>,
);
