/**
 * FormProgressSidebar - Progress tracking sidebar for the form.
 *
 * Shows:
 * - Which sections are filled and which are not
 * - Progress bar percentage
 * - Distinction between required and recommended fields
 * - Click to navigate to section
 * - Calculate button when all required fields are filled
 */

import { Button, Progress, Tooltip } from 'antd';
import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  WarningOutlined,
  CalculatorOutlined,
} from '@ant-design/icons';
import type { ProgressItem, ValidationWarning } from '../hooks/useFormProgress';

interface FormProgressSidebarProps {
  items: ProgressItem[];
  warnings: ValidationWarning[];
  onNavigate: (panelKey: string) => void;
  onCalculate: () => void;
  canCalculate: boolean;
  isCalculating: boolean;
  requiredProgress: number;
}

// Map progress item keys to Collapse panel keys
const itemToPanelKey: Record<string, string> = {
  birth_year: 'personal',
  employment_period: 'employment',
  work_pattern: 'patterns',
  salary_tier: 'salary',
  training_fund_tiers: 'toggles',
  filing_date: 'settings',
  termination_reason: 'settings',
  case_name: 'case',
  employee_name: 'personal',
  id_number: 'personal',
  defendant_name: 'defendant',
};

export default function FormProgressSidebar({
  items,
  warnings,
  onNavigate,
  onCalculate,
  canCalculate,
  isCalculating,
  requiredProgress,
}: FormProgressSidebarProps) {
  const requiredItems = items.filter(item => item.type === 'required');
  const recommendedItems = items.filter(item => item.type === 'recommended');

  // Progress bar color based on percentage
  const getProgressColor = (percent: number): string => {
    if (percent >= 100) return 'var(--c-accent)'; // Green
    if (percent >= 50) return 'var(--c-warn)'; // Yellow
    return 'var(--c-danger)'; // Red
  };

  const handleItemClick = (itemKey: string) => {
    const panelKey = itemToPanelKey[itemKey];
    if (panelKey) {
      onNavigate(panelKey);
    }
  };

  const handleWarningClick = (warning: ValidationWarning) => {
    onNavigate(warning.panelKey);
  };

  return (
    <div
      style={{
        backgroundColor: 'var(--c-surface)',
        borderRadius: 8,
        padding: 16,
        border: '1px solid rgba(154, 123, 47, 0.2)',
        display: 'flex',
        flexDirection: 'column',
        gap: 16,
        height: 'fit-content',
        maxHeight: 'calc(100vh - 120px)',
        overflowY: 'auto',
      }}
    >
      {/* Header */}
      <div style={{ textAlign: 'center', color: 'var(--c-text)', fontWeight: 600 }}>
        התקדמות הטופס
      </div>

      {/* Progress bar */}
      <div>
        <Progress
          percent={requiredProgress}
          strokeColor={getProgressColor(requiredProgress)}
          trailColor="rgba(154, 123, 47, 0.1)"
          format={(percent) => (
            <span style={{ color: getProgressColor(percent || 0) }}>
              {percent}%
            </span>
          )}
        />
      </div>

      {/* Required fields */}
      <div>
        <div style={{
          color: 'var(--c-text-2)',
          fontSize: 12,
          marginBottom: 8,
          fontWeight: 500,
        }}>
          שדות חובה
        </div>
        {requiredItems.map(item => (
          <div
            key={item.key}
            onClick={() => handleItemClick(item.key)}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              padding: '6px 8px',
              borderRadius: 4,
              cursor: 'pointer',
              transition: 'background-color 0.2s',
              marginBottom: 4,
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.backgroundColor = 'rgba(154, 123, 47, 0.1)';
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.backgroundColor = 'transparent';
            }}
          >
            {item.fulfilled ? (
              <CheckCircleOutlined style={{ color: 'var(--c-accent)', fontSize: 16 }} />
            ) : (
              <CloseCircleOutlined style={{ color: 'var(--c-danger)', fontSize: 16 }} />
            )}
            <span style={{
              color: item.fulfilled ? 'var(--c-accent)' : 'var(--c-danger)',
              fontSize: 14,
            }}>
              {item.label}
            </span>
          </div>
        ))}
      </div>

      {/* Recommended fields */}
      <div>
        <div style={{
          color: 'var(--c-text-2)',
          fontSize: 12,
          marginBottom: 8,
          fontWeight: 500,
        }}>
          מומלץ למלא
        </div>
        {recommendedItems.map(item => (
          <div
            key={item.key}
            onClick={() => handleItemClick(item.key)}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              padding: '6px 8px',
              borderRadius: 4,
              cursor: 'pointer',
              transition: 'background-color 0.2s',
              marginBottom: 4,
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.backgroundColor = 'rgba(154, 123, 47, 0.1)';
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.backgroundColor = 'transparent';
            }}
          >
            {item.fulfilled ? (
              <CheckCircleOutlined style={{ color: 'var(--c-accent)', opacity: 0.7, fontSize: 16 }} />
            ) : (
              <WarningOutlined style={{ color: 'var(--c-warn)', fontSize: 16 }} />
            )}
            <span style={{
              color: item.fulfilled ? 'rgba(154, 123, 47, 0.7)' : 'var(--c-warn)',
              fontSize: 14,
            }}>
              {item.label}
            </span>
          </div>
        ))}
      </div>

      {/* Validation warnings */}
      {warnings.length > 0 && (
        <div>
          <div style={{
            color: 'var(--c-warn)',
            fontSize: 12,
            marginBottom: 8,
            fontWeight: 500,
          }}>
            אזהרות
          </div>
          {warnings.map(warning => (
            <div
              key={warning.key}
              onClick={() => handleWarningClick(warning)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                padding: '6px 8px',
                borderRadius: 4,
                cursor: 'pointer',
                transition: 'background-color 0.2s',
                marginBottom: 4,
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.backgroundColor = 'rgba(255, 217, 61, 0.1)';
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.backgroundColor = 'transparent';
              }}
            >
              <WarningOutlined style={{ color: 'var(--c-warn)', fontSize: 16 }} />
              <span style={{ color: 'var(--c-warn)', fontSize: 13 }}>
                {warning.message}
              </span>
            </div>
          ))}
        </div>
      )}

      {/* Calculate button */}
      <div style={{ marginTop: 'auto', paddingTop: 16 }}>
        <Tooltip
          title={!canCalculate ? 'כדי לחשב יש למלא את כל שדות החובה.' : ''}
          placement="top"
        >
          <Button
            type="primary"
            size="large"
            block
            icon={<CalculatorOutlined />}
            onClick={onCalculate}
            disabled={!canCalculate}
            loading={isCalculating}
            style={{
              height: 48,
              fontSize: 16,
              fontWeight: 600,
              ...(canCalculate && !isCalculating ? {
                backgroundColor: 'var(--c-accent)',
                borderColor: 'var(--c-accent)',
                boxShadow: '0 0 20px rgba(154, 123, 47, 0.4)',
                animation: 'pulse 2s infinite',
              } : {}),
            }}
          >
            חשב
          </Button>
        </Tooltip>
      </div>

      {/* Pulse animation for the calculate button */}
      <style>{`
        @keyframes pulse {
          0% {
            box-shadow: 0 0 10px rgba(154, 123, 47, 0.4);
          }
          50% {
            box-shadow: 0 0 25px rgba(154, 123, 47, 0.6);
          }
          100% {
            box-shadow: 0 0 10px rgba(154, 123, 47, 0.4);
          }
        }
      `}</style>
    </div>
  );
}
