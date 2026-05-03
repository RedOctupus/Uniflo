import { useEffect, useRef } from "react"

interface AsciiDotsFullscreenProps {
  backgroundColor?: string
  textColor?: string
  density?: number
  animationSpeed?: number
  removeWaveLine?: boolean
}

const CHARS =
  "⠁⠂⠄⠈⠐⠠⡀⢀⠃⠅⠘⠨⠊⠋⠌⠍⠎⠏⠑⠒⠓⠔⠕⠖⠗⠙⠚⠛⠜⠝⠞⠟⠡⠢⠣⠤⠥⠦⠧⠩⠪⠫⠬⠭⠮⠯⠱⠲⠳⠴⠵⠶⠷⠹⠺⠻⠼⠽⠾⠿"

/** Target interval between redraws (~33ms ≈ 30fps). Full-speed rAF was burning CPU on large canvases. */
const FRAME_INTERVAL_MS = 1000 / 30

export default function BlinkingAsciiDots({
  backgroundColor = "#faf9f5",
  textColor = "133, 120, 108",
  density = 1,
  animationSpeed = 0.75,
  removeWaveLine = true,
}: AsciiDotsFullscreenProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const mouseRef = useRef({ x: -9999, y: -9999 })
  const timeRef = useRef<number>(0)
  const animationFrameId = useRef<number | null>(null)
  const pendingMouseRafRef = useRef<number | null>(null)
  const clickWaves = useRef<Array<{ x: number; y: number; time: number; intensity: number }>>([])
  const gridDimsRef = useRef({ cols: 0, rows: 0, cellSize: 16 })

  const isTransparent = backgroundColor === "transparent"

  useEffect(() => {
    const canvas = canvasRef.current
    const container = containerRef.current
    if (!canvas || !container) return

    const canvasEl = canvas
    const containerEl = container

    const ctx = canvasEl.getContext("2d", { alpha: true })
    if (!ctx) return

    const context = ctx

    const mq = window.matchMedia("(prefers-reduced-motion: reduce)")
    let reducedMotion = mq.matches

    const getWaveValue = (x: number, y: number, time: number) => {
      const wave1 = Math.sin(x * 0.05 + time * 0.5) * Math.cos(y * 0.05 - time * 0.3)
      const wave2 = Math.sin((x + y) * 0.04 + time * 0.7) * 0.5
      const wave3 = Math.cos(x * 0.06 - y * 0.06 + time * 0.4) * 0.3
      return (wave1 + wave2 + wave3) / 2
    }

    const getClickWaveInfluence = (x: number, y: number, currentTime: number) => {
      let totalInfluence = 0
      for (const wave of clickWaves.current) {
        const age = currentTime - wave.time
        const maxAge = 5000
        if (age >= maxAge) continue
        const dx = x - wave.x
        const dy = y - wave.y
        const distance = Math.sqrt(dx * dx + dy * dy)
        const waveRadius = (age / maxAge) * 500
        const waveWidth = 100
        if (Math.abs(distance - waveRadius) < waveWidth) {
          const waveStrength = (1 - age / maxAge) * wave.intensity
          const proximityToWave = 1 - Math.abs(distance - waveRadius) / waveWidth
          totalInfluence += waveStrength * proximityToWave * Math.sin((distance - waveRadius) * 0.05)
        }
      }
      return totalInfluence
    }

    const getMouseInfluence = (x: number, y: number) => {
      const dx = x - mouseRef.current.x
      const dy = y - mouseRef.current.y
      const distance = Math.sqrt(dx * dx + dy * dy)
      return Math.max(0, 1 - distance / 200)
    }

    function updateGridDims() {
      const width = containerEl.clientWidth
      const height = containerEl.clientHeight
      const cellSize = 16 / density
      gridDimsRef.current = {
        cols: Math.ceil(width / cellSize),
        rows: Math.ceil(height / cellSize),
        cellSize,
      }
    }

    function handleResize() {
      canvasEl.width = containerEl.clientWidth
      canvasEl.height = containerEl.clientHeight
      updateGridDims()
      if (reducedMotion) {
        paint(Date.now())
      }
    }

    function flushMousePosition(e: MouseEvent) {
      const rect = containerEl.getBoundingClientRect()
      mouseRef.current.x = e.clientX - rect.left
      mouseRef.current.y = e.clientY - rect.top
      pendingMouseRafRef.current = null
    }

    function handleMouseMoveWindow(e: MouseEvent) {
      if (pendingMouseRafRef.current != null) return
      pendingMouseRafRef.current = window.requestAnimationFrame(() => flushMousePosition(e))
    }

    function handleMouseDown(e: MouseEvent) {
      const rect = containerEl.getBoundingClientRect()
      const x = e.clientX - rect.left
      const y = e.clientY - rect.top
      clickWaves.current.push({ x, y, time: Date.now(), intensity: 2.5 })
      const now = Date.now()
      clickWaves.current = clickWaves.current.filter((wave) => now - wave.time < 5000)
    }

    function paint(wallMs: number) {
      const { cols, rows, cellSize } = gridDimsRef.current

      if (isTransparent) {
        context.clearRect(0, 0, canvasEl.width, canvasEl.height)
      } else {
        context.fillStyle = backgroundColor
        context.fillRect(0, 0, canvasEl.width, canvasEl.height)
      }

      context.font = `${cellSize}px monospace`
      context.textAlign = "center"
      context.textBaseline = "middle"

      const t = timeRef.current

      for (let y = 0; y < rows; y++) {
        for (let x = 0; x < cols; x++) {
          const posX = x * cellSize + cellSize / 2
          const posY = y * cellSize + cellSize / 2

          let waveValue = getWaveValue(posX, posY, t)

          const mouseInfluence = getMouseInfluence(posX, posY)
          if (mouseInfluence > 0) {
            waveValue += mouseInfluence * Math.sin(t * 3) * 0.5
          }

          waveValue += getClickWaveInfluence(posX, posY, wallMs)

          const normalizedValue = (waveValue + 1) / 2

          if (Math.abs(waveValue) > 0.15) {
            const charIndex = Math.floor(normalizedValue * CHARS.length)
            const char = CHARS[Math.min(CHARS.length - 1, Math.max(0, charIndex))]
            const opacity = Math.min(0.9, Math.max(0.3, 0.4 + normalizedValue * 0.5))
            context.fillStyle = `rgba(${textColor}, ${opacity})`
            context.fillText(char, posX, posY)
          }
        }
      }

      if (!removeWaveLine) {
        clickWaves.current.forEach((wave) => {
          const age = wallMs - wave.time
          const maxAge = 5000
          if (age < maxAge) {
            const progress = age / maxAge
            const radius = progress * 500
            const alpha = (1 - progress) * 0.2 * wave.intensity
            context.beginPath()
            context.strokeStyle = `rgba(${textColor}, ${alpha})`
            context.lineWidth = 1
            context.arc(wave.x, wave.y, radius, 0, 2 * Math.PI)
            context.stroke()
          }
        })
      }
    }

    let rafLoopHandle: number | null = null
    let prevFrameTs = 0

    function stopLoop() {
      if (rafLoopHandle != null) {
        cancelAnimationFrame(rafLoopHandle)
        rafLoopHandle = null
      }
      animationFrameId.current = null
    }

    function loop(ts: number) {
      rafLoopHandle = requestAnimationFrame(loop)
      animationFrameId.current = rafLoopHandle

      if (document.visibilityState === "hidden") return

      if (!prevFrameTs) {
        prevFrameTs = ts
        paint(Date.now())
        return
      }

      if (ts - prevFrameTs < FRAME_INTERVAL_MS) return

      const elapsedSec = Math.min(0.08, (ts - prevFrameTs) / 1000)
      prevFrameTs = ts
      timeRef.current += animationSpeed * elapsedSec * 60 * 0.016

      paint(Date.now())
    }

    function startLoop() {
      stopLoop()
      prevFrameTs = 0
      rafLoopHandle = requestAnimationFrame(loop)
      animationFrameId.current = rafLoopHandle
    }

    function applyMotionPreference() {
      stopLoop()
      if (reducedMotion) {
        paint(Date.now())
      } else if (document.visibilityState === "visible") {
        startLoop()
      }
    }

    function onVisibilityChange() {
      if (document.visibilityState === "hidden") {
        stopLoop()
      } else if (!reducedMotion) {
        startLoop()
      }
    }

    function onReducedMotionChange() {
      reducedMotion = mq.matches
      applyMotionPreference()
    }

    handleResize()

    window.addEventListener("resize", handleResize)
    window.addEventListener("mousemove", handleMouseMoveWindow)
    window.addEventListener("mousedown", handleMouseDown)
    document.addEventListener("visibilitychange", onVisibilityChange)
    mq.addEventListener("change", onReducedMotionChange)

    applyMotionPreference()

    return () => {
      window.removeEventListener("resize", handleResize)
      window.removeEventListener("mousemove", handleMouseMoveWindow)
      window.removeEventListener("mousedown", handleMouseDown)
      document.removeEventListener("visibilitychange", onVisibilityChange)
      mq.removeEventListener("change", onReducedMotionChange)
      stopLoop()
      if (pendingMouseRafRef.current != null) {
        cancelAnimationFrame(pendingMouseRafRef.current)
        pendingMouseRafRef.current = null
      }
    }
  }, [backgroundColor, textColor, density, animationSpeed, removeWaveLine, isTransparent])

  return (
    <div
      ref={containerRef}
      className="pointer-events-none absolute inset-0 z-0 h-full w-full overflow-hidden"
      style={isTransparent ? undefined : { backgroundColor }}
    >
      <canvas ref={canvasRef} className="block h-full w-full" />
    </div>
  )
}
