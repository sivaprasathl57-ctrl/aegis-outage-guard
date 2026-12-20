import React from 'react'

interface State {
  hasError: boolean
  message: string
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, State> {
  constructor(props: { children: React.ReactNode }) {
    super(props)
    this.state = { hasError: false, message: '' }
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-[#060b16] text-slate-100 flex items-center justify-center p-8">
          <div className="panel p-8 max-w-md space-y-4">
            <h2 className="text-xl font-bold text-rose-400">UI Panel Isolated Error</h2>
            <p className="text-sm text-slate-300">{this.state.message}</p>
            <button
              className="btn-primary"
              onClick={() => this.setState({ hasError: false, message: '' })}
            >
              Recover View
            </button>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}
