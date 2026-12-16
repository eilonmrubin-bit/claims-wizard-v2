import type { FC, ReactNode } from 'react';

/** The Settings dialog's row (name + "?" on the start side, control on the end side). */
export type SettingsRow = FC<{ title: string; help?: ReactNode; value?: ReactNode; stacked?: boolean; children: ReactNode }>;
