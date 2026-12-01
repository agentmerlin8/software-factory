export default function App() {
  const [tasks, setTasks] = useState([]);
  const [announcement, setAnnouncement] = useState("");
  function submit() {
    const t = addTask(title);
    setTasks([...tasks, t]);
    setAnnouncement(`Added ${t.title}.`);
  }
  return <><button onClick={submit}>Add</button><p role="status" aria-live="polite">{announcement}</p></>;
}
