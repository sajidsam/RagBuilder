export default function Toast({ message, visible }) {
  return (
    <div id="toast" className={visible ? 'show' : ''} role="status">
      {message}
    </div>
  )
}
