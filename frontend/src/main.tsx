import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
import './dayjsSetup';
import App from './App.tsx';
import { PreferencesProvider } from './components/PreferencesProvider';
import ErrorBoundary from './app/ErrorBoundary';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <PreferencesProvider>
      <ErrorBoundary>
        <App />
      </ErrorBoundary>
    </PreferencesProvider>
  </StrictMode>,
);
