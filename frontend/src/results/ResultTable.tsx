/**
 * Results tables: a column whose every cell is empty ("—", "-", 0 or nothing) is left out
 * (user rule 9.12: no empty or immaterial columns). Settings › תוצאות › עמודות ללא סכומים shows them.
 * The first column (what the row is) always stays.
 */
import { Children, cloneElement, isValidElement, useMemo } from 'react';
import type { ReactNode } from 'react';
import { Table } from 'antd';
import type { TableProps } from 'antd';
import { usePreferences } from '../preferences';

const EMPTY_TEXT = /^[-—–]?$|^[-—–]?0+(\.0+)?%?$/;

/** A cell shows nothing worth a column: no text, a dash or a zero. An icon alone is something. */
function isEmptyNode(node: ReactNode): boolean {
  if (node === null || node === undefined || node === false || node === true) return true;
  if (typeof node === 'string' || typeof node === 'number') {
    const text = String(node).replace(/[⁦-⁩‎‏₪,\s]/g, '');
    return EMPTY_TEXT.test(text);
  }
  if (Array.isArray(node)) return node.every(isEmptyNode);
  if (isValidElement(node)) {
    const children = (node.props as { children?: ReactNode }).children;
    return children === undefined ? false : isEmptyNode(children);
  }
  return false;
}

type AnyColumn = {
  dataIndex?: string | number | readonly (string | number)[];
  render?: (value: unknown, record: unknown, index: number) => ReactNode;
  children?: AnyColumn[];
};

function cellValue(record: unknown, dataIndex: AnyColumn['dataIndex']): unknown {
  if (dataIndex === undefined) return undefined;
  const path = Array.isArray(dataIndex) ? dataIndex : [dataIndex];
  return path.reduce<unknown>((v, k) => (v == null ? v : (v as Record<string | number, unknown>)[k as string]), record);
}

function columnIsEmpty(col: AnyColumn, rows: readonly unknown[]): boolean {
  if (col.children?.length) return col.children.every((c) => columnIsEmpty(c, rows));
  if (!col.render && col.dataIndex === undefined) return false;
  try {
    return rows.every((row, i) => {
      const value = cellValue(row, col.dataIndex);
      const shown = col.render ? col.render(value, row, i) : (value as ReactNode);
      // A render that answers cell props ({ children, props }) is checked by its children
      const content = shown && typeof shown === 'object' && !isValidElement(shown) && !Array.isArray(shown) && 'children' in shown
        ? (shown as { children: ReactNode }).children
        : shown;
      return isEmptyNode(content);
    });
  } catch {
    return false;
  }
}

/** Summary rows address cells by column index: drop the hidden columns' cells and renumber the rest. */
function pruneSummary(node: ReactNode, hidden: number[]): ReactNode {
  return Children.map(node, (child) => {
    if (!isValidElement(child)) return child;
    const props = child.props as { index?: number; colSpan?: number; children?: ReactNode };
    if (child.type === Table.Summary.Cell && typeof props.index === 'number') {
      const start = props.index;
      const span = props.colSpan ?? 1;
      const inside = hidden.filter((h) => h >= start && h < start + span).length;
      if (inside >= span) return null;
      const before = hidden.filter((h) => h < start).length;
      return cloneElement(child as React.ReactElement<{ index: number; colSpan?: number }>, {
        index: start - before,
        ...(props.colSpan ? { colSpan: span - inside } : {}),
      });
    }
    return props.children === undefined
      ? child
      : cloneElement(child as React.ReactElement<{ children?: ReactNode }>, {}, pruneSummary(props.children, hidden));
  });
}

function ResultTableInner<T extends object>(props: TableProps<T>) {
  const showAll = usePreferences().prefs.show_empty_columns;
  const { columns, dataSource, summary } = props;
  const hidden = useMemo(() => {
    if (showAll || !columns || !dataSource?.length) return [];
    return columns.flatMap((c, i) => (i > 0 && columnIsEmpty(c as AnyColumn, dataSource) ? [i] : []));
  }, [showAll, columns, dataSource]);
  if (!hidden.length) return <Table<T> {...props} />;
  return (
    <Table<T>
      {...props}
      columns={columns?.filter((_, i) => !hidden.includes(i))}
      summary={summary && ((data) => pruneSummary(summary(data), hidden))}
    />
  );
}

export const ResultTable = Object.assign(ResultTableInner, { Summary: Table.Summary });
