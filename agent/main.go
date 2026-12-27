// Linux read-only host metrics collector.
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/exec"
	"strconv"
	"strings"
	"syscall"
	"time"
)

func read(path string) string {
	v, err := os.ReadFile(path)
	if err != nil {
		panic(err)
	}
	return string(v)
}
func num(s string) float64 { v, _ := strconv.ParseFloat(s, 64); return v }

type metrics struct{ total, idle, rx, tx, uptime float64 }

func snapshot() metrics {
	m := metrics{}
	cpu := strings.Fields(strings.Split(read("/proc/stat"), "\n")[0])
	for _, n := range cpu[1:9] {
		m.total += num(n)
	}
	m.idle = num(cpu[4]) + num(cpu[5])
	for _, line := range strings.Split(read("/proc/net/dev"), "\n") {
		f := strings.Fields(line)
		if len(f) < 17 || f[0] == "lo:" || strings.HasPrefix(f[0], "veth") || strings.HasPrefix(f[0], "br-") || strings.HasPrefix(f[0], "docker") {
			continue
		}
		m.rx += num(f[1])
		m.tx += num(f[9])
	}
	m.uptime = num(strings.Fields(read("/proc/uptime"))[0])
	return m
}
func report(prev, cur metrics) error {
	mem := map[string]float64{}
	for _, line := range strings.Split(read("/proc/meminfo"), "\n") {
		f := strings.Fields(line)
		if len(f) > 1 {
			mem[f[0]] = num(f[1])
		}
	}
	var disk syscall.Statfs_t
	if err := syscall.Statfs("/", &disk); err != nil {
		return err
	}
	elapsed := (cur.uptime - prev.uptime) * 1000000
	containers := []string{}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	if out, err := exec.CommandContext(ctx, "docker", "ps", "-a", "--format", "{{.Names}} · {{.Status}}").Output(); err == nil && len(out) > 0 {
		containers = strings.Split(strings.TrimSpace(string(out)), "\n")
	}
	if out, err := os.ReadFile("/run/kanban-containers"); err == nil && len(out) > 0 {
		containers = strings.Split(strings.TrimSpace(string(out)), "\n")
	}
	payload, err := json.Marshal(map[string]any{"cpu": 100 * (1 - (cur.idle-prev.idle)/(cur.total-prev.total)), "ram": 100 * (1 - mem["MemAvailable:"]/mem["MemTotal:"]), "disk": 100 * (1 - float64(disk.Bfree)/float64(disk.Blocks)), "rx": max(0, (cur.rx-prev.rx)/elapsed), "tx": max(0, (cur.tx-prev.tx)/elapsed), "uptime": cur.uptime, "containers": containers})
	if err != nil {
		return err
	}
	req, err := http.NewRequest("POST", "https://kanban.zhipinerp.com/api/report", bytes.NewReader(payload))
	if err != nil {
		return err
	}
	req.Header.Set("Authorization", "Bearer "+os.Getenv("KANBAN_TOKEN"))
	req.Header.Set("Content-Type", "application/json")
	client := http.Client{Timeout: 10 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	resp, err := client.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return fmt.Errorf("report: %d", resp.StatusCode)
	}
	return nil
}
func main() {
	if os.Getenv("KANBAN_TOKEN") == "" {
		log.Fatal("Missing KANBAN_TOKEN")
	}
	prev := snapshot()
	for range time.Tick(15 * time.Second) {
		cur := snapshot()
		if err := report(prev, cur); err != nil {
			log.Print(err)
		}
		prev = cur
	}
}
