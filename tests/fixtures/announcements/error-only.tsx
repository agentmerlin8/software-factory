export default function App() {
  const [tasks, setTasks] = useState([]);
  function submit() { const t = addTask(title); setTasks([...tasks, t]); }
  return <p role={failed ? "alert" : undefined}>{hint}</p>;
}
