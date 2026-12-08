import type { Dispatch, SetStateAction } from 'react';
import { Button, Checkbox, Divider, message } from 'antd';
import dayjs from 'dayjs';
import type { UpdateField } from './types';
import type { SSOTInput } from '../types';

export function useSnapHandlers({ formData, updateField, snapSelections, setSnapSelections }: {
  formData: SSOTInput;
  updateField: UpdateField;
  snapSelections: Record<string, number[]>;
  setSnapSelections: Dispatch<SetStateAction<Record<string, number[]>>>;
}) {
  // Helper: toggle period selection for SNAP
  const toggleSnapSelection = (id: string, periodIndex: number) => {
    setSnapSelections((prev) => {
      const current = prev[id] || [];
      const exists = current.includes(periodIndex);
      return {
        ...prev,
        [id]: exists
          ? current.filter((i) => i !== periodIndex)
          : [...current, periodIndex],
      };
    });
  };

  // Helper: compute min start, max end from multiple periods
  const computeSnapRange = (periodIndices: number[]): { start: string; end: string } | null => {
    if (periodIndices.length === 0) return null;
    const periods = periodIndices
      .map((i) => formData.employment_periods[i])
      .filter((p) => p && p.start && p.end);
    if (periods.length === 0) return null;

    const starts = periods.map((p) => p.start).sort();
    const ends = periods.map((p) => p.end).sort();
    return {
      start: starts[0],
      end: ends[ends.length - 1],
    };
  };

  // SNAP work pattern to multiple periods (uses min start, max end)
  const snapWorkPatternToMultiple = (patternIndex: number, periodIndices: number[]) => {
    const range = computeSnapRange(periodIndices);
    if (!range) return;
    const updated = [...formData.work_patterns];
    updated[patternIndex] = {
      ...updated[patternIndex],
      start: range.start,
      end: range.end,
    };
    updateField('work_patterns', updated);
    // Clear selection after snap
    setSnapSelections((prev) => {
      const newSel = { ...prev };
      delete newSel[formData.work_patterns[patternIndex].id];
      return newSel;
    });
    message.success(`דפוס עבודה ${patternIndex + 1} הותאם ל-${periodIndices.length} תקופות`);
  };

  // SNAP salary tier to multiple periods
  const snapSalaryTierToMultiple = (tierIndex: number, periodIndices: number[]) => {
    const range = computeSnapRange(periodIndices);
    if (!range) return;
    const updated = [...formData.salary_tiers];
    updated[tierIndex] = {
      ...updated[tierIndex],
      start: range.start,
      end: range.end,
    };
    updateField('salary_tiers', updated);
    // Clear selection after snap
    setSnapSelections((prev) => {
      const newSel = { ...prev };
      delete newSel[formData.salary_tiers[tierIndex].id];
      return newSel;
    });
    message.success(`מדרגת שכר ${tierIndex + 1} הותאמה ל-${periodIndices.length} תקופות`);
  };

  // SNAP to all employment periods
  const snapWorkPatternToAll = (patternIndex: number) => {
    const allIndices = formData.employment_periods.map((_, i) => i);
    snapWorkPatternToMultiple(patternIndex, allIndices);
  };

  const snapSalaryTierToAll = (tierIndex: number) => {
    const allIndices = formData.employment_periods.map((_, i) => i);
    snapSalaryTierToMultiple(tierIndex, allIndices);
  };

  // Render SNAP popover content for multi-select
  const renderSnapContent = (
    id: string,
    onSnapSelected: (indices: number[]) => void,
    onSnapAll: () => void
  ) => {
    const selected = snapSelections[id] || [];
    if (formData.employment_periods.length === 0) {
      return <div style={{ padding: 8, color: 'var(--c-text-2)' }}>אין תקופות העסקה</div>;
    }
    return (
      <div style={{ minWidth: 260 }}>
        {formData.employment_periods.map((period, index) => (
          <div key={index} style={{ padding: '4px 0' }}>
            <Checkbox
              checked={selected.includes(index)}
              onChange={() => toggleSnapSelection(id, index)}
            >
              תקופה {index + 1}: {period.start ? dayjs(period.start).format('DD.MM.YYYY') : '?'} - {period.end ? dayjs(period.end).format('DD.MM.YYYY') : '?'}
            </Checkbox>
          </div>
        ))}
        <Divider style={{ margin: '8px 0' }} />
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <Button
            size="small"
            type="primary"
            disabled={selected.length === 0}
            onClick={() => onSnapSelected(selected)}
            block
          >
            התאם לנבחרות ({selected.length})
          </Button>
          <Button
            size="small"
            onClick={onSnapAll}
            block
          >
            התאם לכולן
          </Button>
        </div>
      </div>
    );
  };

  return {
    toggleSnapSelection,
    computeSnapRange,
    snapWorkPatternToMultiple,
    snapSalaryTierToMultiple,
    snapWorkPatternToAll,
    snapSalaryTierToAll,
    renderSnapContent,
  };
}

export type SnapHandlers = ReturnType<typeof useSnapHandlers>;
