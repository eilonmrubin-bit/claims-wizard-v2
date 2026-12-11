import { Component } from 'react';
import type { ErrorInfo, ReactNode } from 'react';
import { Button, Result } from 'antd';

type Props = {
  children: ReactNode;
  /** Action for the button; without it the button reloads the page */
  onBack?: () => void;
  backText?: string;
};

/** Shows a Hebrew message instead of a blank screen when rendering fails. */
export default class ErrorBoundary extends Component<Props, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('render error', error, info.componentStack);
  }

  private back = () => {
    this.setState({ failed: false });
    if (this.props.onBack) this.props.onBack();
    else window.location.reload();
  };

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <Result
        status="warning"
        title="לא ניתן להציג את הלקוח"
        subTitle="ייתכן שקובץ הלקוח פגום, או שחסרים בו נתונים."
        extra={
          <Button type="primary" onClick={this.back}>
            {this.props.backText ?? 'טען מחדש'}
          </Button>
        }
      />
    );
  }
}
