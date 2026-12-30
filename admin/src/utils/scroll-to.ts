export function scrollTo(top: number, _duration: number) {
  document.querySelector('.app-main')?.scrollTo({ top, behavior: 'smooth' })
}
