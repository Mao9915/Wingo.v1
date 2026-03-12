import streamlit as st
import pandas as pd
import numpy as np
import os
import time

# --- 1. 初始化配置 ---
st.set_page_config(page_title="AI 战略终端 - 自动同步版", layout="wide")

if 'data' not in st.session_state:
    st.session_state.data = {
        'groups': [(['B'] * 10)], # 存储预测序列
        'results_history': [],     # 实际开奖历史 (B/S)
        'ai_suggest_history': [],  # 存储AI历次给出的深度建议
        'total_hits': 0, 
        'total_rounds': 0,
        'history_streaks': {i: [] for i in range(10)}, 
        'row_weights': np.ones(10),
        'last_ai_suggest': None,
    }

d = st.session_state.data

# --- 2. 核心逻辑函数 ---
def add_val(val):
    """录入结果并触发计算"""
    # 记录总战绩
    if d['last_ai_suggest'] is not None:
        d['total_rounds'] += 1
        if val == d['last_ai_suggest']: d['total_hits'] += 1
        # 将上一局给出的建议存入历史，用于区间胜率计算
        d['ai_suggest_history'].append(d['last_ai_suggest'])
            
    d['results_history'].append(val)
    prev_preds = d['groups'][-1]
    
    # AI 学习：根据每行的表现动态调整权重
    for i in range(10):
        if prev_preds[i] == val: d['row_weights'][i] += 0.5
        else: d['row_weights'][i] = max(0.1, d['row_weights'][i] - 0.3)
            
    d['groups'].append([val] + prev_preds[:-1])
    
    # 更新断点历史
    for r in range(10):
        matches = [d['groups'][step][r] == d['results_history'][step] for step in range(len(d['results_history']))]
        streaks, current = [], 0
        for m in matches:
            if m: current += 1
            else:
                if current > 0: streaks.append(current)
                current = 0
        if current > 0: streaks.append(current)
        d['history_streaks'][r] = streaks

def undo_last():
    """撤回上一步动作"""
    if len(d['results_history']) > 0:
        last_res = d['results_history'].pop()
        if len(d['ai_suggest_history']) > 0:
            last_sugg = d['ai_suggest_history'].pop()
            if last_sugg == last_res:
                d['total_hits'] -= 1
            d['total_rounds'] -= 1
        d['groups'].pop()
        st.rerun()

def get_window_stats(window):
    """计算区间胜率及趋势"""
    if len(d['ai_suggest_history']) < window:
        return 0, "🆕"
    
    # 当前区间胜率
    curr_results = d['results_history'][-window:]
    curr_preds = d['ai_suggest_history'][-window:]
    hits = sum(1 for r, p in zip(curr_results, curr_preds) if r == p)
    curr_wr = (hits / window) * 100
    
    # 上一个区间的胜率 (用于判断上升/下降)
    prev_wr = 0
    if len(d['ai_suggest_history']) >= window * 2:
        prev_results = d['results_history'][-window*2 : -window]
        prev_preds = d['ai_suggest_history'][-window*2 : -window]
        prev_hits = sum(1 for r, p in zip(prev_results, prev_preds) if r == p)
        prev_wr = (prev_hits / window) * 100
        
        if curr_wr > prev_wr: return curr_wr, "▲ 上升"
        elif curr_wr < prev_wr: return curr_wr, "▼ 下降"
        else: return curr_wr, "📋 平稳"
    
    return curr_wr, "⚙️ 运行中"

# --- 3. 侧边控制台 ---
with st.sidebar:
    st.header("🎮 极速控制台")
    st.subheader("🤖 自动化设置")
    auto_sync = st.toggle("开启自动数据同步")
    bridge_file = "data_bridge.txt"
    
    if auto_sync:
        st.caption("正在监听本地数据...")
        if os.path.exists(bridge_file):
            with open(bridge_file, "r") as f:
                sync_val = f.read().strip().upper()
            if sync_val in ['B', 'S']:
                if len(d['results_history']) == 0 or sync_val != d['results_history'][-1]:
                    add_val(sync_val)
                    st.toast(f"自动同步成功: {sync_val}")
                    time.sleep(1)
                    st.rerun()

    st.divider()
    col_b, col_s = st.columns(2)
    with col_b:
        if st.button("录入 B", use_container_width=True, type="primary"):
            add_val('B'); st.rerun()
    with col_s:
        if st.button("录入 S", use_container_width=True, type="secondary"):
            add_val('S'); st.rerun()
    
    st.divider()
    if st.button("↩️ 撤回上一步", use_container_width=True):
        undo_last()
    if st.button("🗑️ 一键清空所有数据", use_container_width=True):
        st.session_state.clear(); st.rerun()

# --- 4. 战绩看板与规律引擎 ---
st.title("🛡️ AI 战略密度分析终端")
win_rate = (d['total_hits'] / d['total_rounds'] * 100) if d['total_rounds'] > 0 else 0
st.markdown(f"### 📊 全局命中统计: <span style='color:#FF8C00'>{d['total_hits']} / {d['total_rounds']}</span> | 总胜率: <span style='color:#FF8C00'>{win_rate:.1f}%</span>", unsafe_allow_html=True)

st.divider()

recent_res = d['results_history'][-10:]
res_str = "".join(recent_res)

c1, c2 = st.columns([1, 1])

with c1:
    st.subheader("📈 阶段胜率透视 (%)")
    windows = [5, 10, 20, 30, 50]
    
    # 构造展示表格
    stats_list = []
    for w in windows:
        wr, trend = get_window_stats(w)
        trend_color = "red" if "上升" in trend else "green" if "下降" in trend else "white"
        stats_list.append({
            "区间窗口": f"最新 {w} 局",
            "命中率": f"{wr:.1f}%",
            "趋势状态": trend
        })
    
    st.table(pd.DataFrame(stats_list))
    st.caption("注：趋势对比为“当前窗口”与“前一相同长度窗口”的胜率波动。")

with c2:
    st.subheader("🎯 AI 强力建议")
    votes = {'B': 0.0, 'S': 0.0}
    latest_preds = d['groups'][-1]
    
    for i in range(10):
        row_weight = d['row_weights'][i]
        matches = [d['groups'][step][i] == d['results_history'][step] for step in range(len(d['results_history']))]
        current_streak = 0
        if matches:
            for m in reversed(matches):
                if m == matches[-1]: current_streak += 1
                else: break
        
        bonus = 1.0
        if matches and matches[-1]:
            if current_streak >= 4: bonus = 0.5 
            else: bonus = 1.2 
        votes[latest_preds[i]] += row_weight * bonus
    
    if res_str[-4:] == "BBBB": votes['B'] += 5.0
    if res_str[-4:] == "SSSS": votes['S'] += 5.0

    suggest = max(votes, key=votes.get) if any(votes.values()) else "-"
    d['last_ai_suggest'] = suggest
    
    # UI 显示建议
    color = "#FF8C00" if suggest == 'B' else "#00BFFF"
    st.markdown(f"""
        <div style='text-align:center; padding:20px; border:2px solid {color}; border-radius:15px; background-color:rgba(255,140,0,0.05);'>
            <p style='font-size:20px; margin-bottom:0;'>下一局深度推荐</p>
            <h1 style='color:{color}; font-size:120px; margin-top:0;'>{suggest}</h1>
        </div>
    """, unsafe_allow_html=True)

# --- 5. 多路矩阵 (保持原有) ---
st.divider()
st.subheader("📊 多路序列矩阵 (T-0 为下一局预测)")

display_cols = 12
if len(d['groups']) > 0:
    matrix_data = {}
    for i in range(display_cols - 1, -1, -1):
        col_name = f"T-{i}"
        idx = len(d['groups']) - 1 - i
        if idx >= 0: matrix_data[col_name] = d['groups'][idx]
        else: matrix_data[col_name] = [None] * 10
    df = pd.DataFrame(matrix_data)
    
    analysis = []
    for r in range(10):
        cs = "0"
        if len(d['results_history']) > 0:
            is_win = (d['groups'][-2][r] == d['results_history'][-1])
            cnt = 0
            for j in range(len(d['results_history'])-1, -1, -1):
                if (d['groups'][j][r] == d['results_history'][j]) == is_win: cnt += 1
                else: break
            cs = f"{'+' if is_win else '-'}{cnt}"
        bp = max(d['history_streaks'][r]) if d['history_streaks'][r] else 0
        analysis.append({"态": cs, "断点": bp})
    
    final_df = pd.concat([df, pd.DataFrame(analysis)], axis=1)

    def apply_styles(data):
        styles = pd.DataFrame('', index=data.index, columns=data.columns)
        orange = 'background-color: #FF8C00; color: white; font-weight: bold;'
        for i in range(1, display_cols):
            col_name = f"T-{i}"
            res_idx = len(d['results_history']) - i
            if 0 <= res_idx < len(d['results_history']):
                actual = d['results_history'][res_idx]
                for r_idx in range(10):
                    if data.at[r_idx, col_name] == actual:
                        styles.at[r_idx, col_name] = orange
        return styles

    st.dataframe(final_df.style.apply(apply_styles, axis=None), use_container_width=True)