/**
 * Dark colours for Ant Design without re-theming the app.
 *
 * The app's ConfigProvider always uses the light theme (CSS-variable key APP_CSS_VAR_KEY), so a
 * light/dark switch never re-renders the page. This hidden sampler renders every Ant Design
 * component the app uses under the dark theme with its own key; Ant Design writes the dark values
 * of its CSS variables for that key. They are copied into one style element scoped to
 * html[data-theme='dark'], over the app's light variables, so the switch is only data-theme.
 */
import { useLayoutEffect, useMemo } from 'react';
import {
  Alert, Button, Card, Checkbox, Collapse, ConfigProvider, DatePicker, Descriptions, Divider, Dropdown,
  Empty, Form, Input, InputNumber, List, Menu, Modal, Pagination, Popconfirm, Popover, Progress, Radio,
  Result, Row, Col, Segmented, Select, Space, Spin, Statistic, Switch, Table, Tabs, Tag, TimePicker,
  Tooltip, Typography,
} from 'antd';
import heIL from 'antd/locale/he_IL';
import { buildTheme } from './theme';

export const APP_CSS_VAR_KEY = 'cw-antd';
const DARK_CSS_VAR_KEY = 'cw-antd-dark';
const MIRROR_ID = 'cw-antd-dark-vars';

/** Copy Ant Design's dark variables (written for DARK_CSS_VAR_KEY) over the app's variables in dark mode */
function mirrorDarkVars() {
  const parts: string[] = [];
  document.head.querySelectorAll<HTMLStyleElement>(`style[data-token-hash="${DARK_CSS_VAR_KEY}"]`).forEach((el) => {
    parts.push((el.textContent || '').split(`.${DARK_CSS_VAR_KEY}`).join(`html[data-theme='dark'] .${APP_CSS_VAR_KEY}`));
  });
  const css = parts.join('\n');
  let out = document.getElementById(MIRROR_ID) as HTMLStyleElement | null;
  if (!out) {
    out = document.createElement('style');
    out.id = MIRROR_ID;
    document.head.appendChild(out);
  }
  if (out.textContent !== css) out.textContent = css;
}

export default function AntdDarkVars({ motion }: { motion: boolean }) {
  const darkTheme = useMemo(() => {
    const t = buildTheme('dark');
    return { ...t, token: { ...t.token, motion }, cssVar: { key: DARK_CSS_VAR_KEY } };
  }, [motion]);

  // Keep the copy in step with Ant Design's style elements
  useLayoutEffect(() => {
    mirrorDarkVars();
    const mo = new MutationObserver((records) => {
      if (records.every((r) => (r.target as Element).id === MIRROR_ID || (r.target.parentNode as Element | null)?.id === MIRROR_ID)) return;
      mirrorDarkVars();
    });
    mo.observe(document.head, { childList: true, subtree: true, characterData: true });
    return () => mo.disconnect();
  }, []);

  const noop = () => {};
  return (
    <ConfigProvider direction="rtl" locale={heIL} theme={darkTheme}>
      <div style={{ display: 'none' }} aria-hidden="true">
        <Alert title="" />
        <Button />
        <Card />
        <Checkbox />
        <Collapse items={[]} />
        <DatePicker />
        <Descriptions items={[]} />
        <Divider />
        <Dropdown menu={{ items: [] }}><span /></Dropdown>
        <Empty />
        <Form><Form.Item label="x"><Input /></Form.Item></Form>
        <Input.TextArea />
        <InputNumber />
        <List dataSource={[]} />
        <Menu items={[]} />
        <Modal open={false} />
        <Pagination total={1} />
        <Popconfirm title=""><span /></Popconfirm>
        <Popover><span /></Popover>
        <Progress percent={0} />
        <Radio />
        <Radio.Group options={[]} optionType="button" />
        <Result />
        <Row><Col /></Row>
        <Segmented options={[]} />
        <Select />
        <Space />
        <Spin />
        <Statistic value={0} />
        <Switch onChange={noop} />
        <Table dataSource={[]} columns={[]} />
        <Tabs items={[]} />
        <Tag />
        <TimePicker />
        <Tooltip><span /></Tooltip>
        <Typography.Text />
      </div>
    </ConfigProvider>
  );
}
