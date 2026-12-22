// Shield with a small dependency graph inside, plus a heavy wordmark.
export function LogoMark({ size = 40, className = '' }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" role="img" aria-label="DepGuard logo" className={className}>
      <path d="M24 2.5 43 9.5v13.6c0 11.2-8 19.4-19 22.9C13 42.5 5 34.3 5 23.1V9.5Z" className="" />
      <path
        d="M24 15 15.5 28M24 15 32.5 28M15.5 28H32.5"
        className="stroke-white"
        strokeWidth="2.6"
        strokeLinecap="round"
        fill="none"
      />
      <circle cx="24" cy="15" r="4.2" className="fill-white" />
      <circle cx="15.5" cy="28" r="3.6" className="fill-white" />
      <circle cx="32.5" cy="28" r="3.6" className="fill-white" />
    </svg>
  )
}

export default function Logo({ size = 40, textClass = 'text-2xl', accentWord = false, className = '' }) {
  return (
    <span className={`inline-flex items-center gap-3 ${className}`}>
      <LogoMark size={size} />
      <span className={`font-brand font-normal leading-none tracking-tight ${textClass}`}>
        DepGuard
      </span>
    </span>
  )
}
