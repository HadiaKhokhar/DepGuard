import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useDarkMode } from '../hooks/useDarkMode'
import { chartColors } from '../utils/palette'

// data: [{ name, value, shade }]  (shade picks a gray from the palette)
export default function BarBlock({ title, data, note }) {
  const dark = useDarkMode()
  const c = chartColors(dark)
  const summary = data.map((d) => `${d.name}: ${d.value}`).join(', ')
  return (
    <section className="card space-y-2">
      <h3 className="text-sm font-semibold">{title}</h3>
      <div className="h-52" role="img" aria-label={`${title}. ${summary}`}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 20, right: 8, left: -18, bottom: 0 }}>
            <CartesianGrid stroke={c.grid} vertical={false} />
            <XAxis dataKey="name" tick={{ fill: c.ink, fontSize: 12 }} stroke={c.ink} />
            <YAxis allowDecimals={false} tick={{ fill: c.ink, fontSize: 12 }} stroke={c.ink} />
            <Tooltip
              cursor={{ fill: c.grid }}
              contentStyle={{ background: c.surface, border: `1px solid ${c.ink}`, color: c.ink }}
              itemStyle={{ color: c.ink }}
              labelStyle={{ color: c.ink }}
            />
            <Bar dataKey="value" stroke={c.ink} strokeWidth={1.5} isAnimationActive={false}>
              {data.map((d) => <Cell key={d.name} fill={c.fills[d.shade] || c.fills.medium} />)}
              <LabelList dataKey="value" position="top" fill={c.ink} fontSize={12} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-muted">{summary}</p>
      {note && <p className="text-xs text-muted">{note}</p>}
    </section>
  )
}
