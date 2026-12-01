export default function App() {
  const [tasks, setTasks] = useState([]);
  const [announcement, setAnnouncement] = useState("");
  function submit() {
    const t = addTask(title);
    setTasks([...tasks, t]);
    setAnnouncement(`Added ${t.title}.`);
  }
  return <p role="status" aria-live="polite">{announcement}</p>;
}
