"""
定投记录本
DCA (Dollar Cost Averaging) Tracker - 追踪定投，记录成长！

Copyright (c) 2025 ZYER
All rights reserved.

Author: ZYER
GitHub: https://github.com/zyerai
"""

import sqlite3
from datetime import datetime, date
from flask import Flask, render_template, request, jsonify, redirect, url_for

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dca-tracker-secret-key'
DATABASE = 'dca_tracker.db'


def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化数据库"""
    conn = get_db()
    cursor = conn.cursor()

    # 定投计划表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            symbol TEXT NOT NULL,
            target_amount REAL,
            frequency TEXT DEFAULT 'monthly',
            status TEXT DEFAULT 'active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            notes TEXT
        )
    ''')

    # 定投记录表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS investments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            price REAL NOT NULL,
            quantity REAL NOT NULL,
            invest_date DATE NOT NULL,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (plan_id) REFERENCES plans (id)
        )
    ''')

    conn.commit()
    conn.close()


@app.context_processor
def utility_processor():
    """模板工具函数"""
    def format_currency(amount):
        if amount is None:
            return '$0.00'
        return f'${amount:,.2f}'

    def format_number(number):
        if number is None:
            return '0'
        return f'{number:,.4f}'.rstrip('0').rstrip('.')

    def frequency_label(freq):
        """频率对应的中文标签"""
        freq_map = {
            'daily': '每日',
            'weekly': '每周',
            'monthly': '每月',
            'biweekly': '每两周'
        }
        return freq_map.get(freq, freq)

    return dict(format_currency=format_currency, format_number=format_number, frequency_label=frequency_label)


# ==================== 路由 ====================

@app.route('/')
def index():
    """首页 - 计划列表"""
    conn = get_db()
    cursor = conn.cursor()

    # 获取所有计划及统计
    cursor.execute('''
        SELECT p.*,
               COUNT(DISTINCT i.id) as investment_count,
               COALESCE(SUM(i.amount), 0) as total_invested,
               COALESCE(SUM(i.quantity), 0) as total_quantity,
               COALESCE(AVG(i.price), 0) as avg_price
        FROM plans p
        LEFT JOIN investments i ON p.id = i.plan_id
        WHERE p.status = 'active'
        GROUP BY p.id
        ORDER BY p.created_at DESC
    ''')
    plans = cursor.fetchall()

    # 计算总统计
    total_invested = sum(p['total_invested'] for p in plans)
    total_plans = len(plans)

    conn.close()
    return render_template('index.html',
                          plans=plans,
                          total_invested=total_invested,
                          total_plans=total_plans)


@app.route('/plan/<int:plan_id>')
def plan_detail(plan_id):
    """计划详情页"""
    conn = get_db()
    cursor = conn.cursor()

    # 获取计划信息
    cursor.execute('SELECT * FROM plans WHERE id = ?', (plan_id,))
    plan = cursor.fetchone()

    if not plan:
        conn.close()
        return redirect(url_for('index'))

    # 获取定投记录
    cursor.execute('''
        SELECT * FROM investments
        WHERE plan_id = ?
        ORDER BY invest_date DESC
    ''', (plan_id,))
    investments = cursor.fetchall()

    # 计算统计
    total_invested = sum(i['amount'] for i in investments)
    total_quantity = sum(i['quantity'] for i in investments)
    avg_price = total_invested / total_quantity if total_quantity > 0 else 0

    conn.close()
    return render_template('plan_detail.html',
                          plan=plan,
                          investments=investments,
                          total_invested=total_invested,
                          total_quantity=total_quantity,
                          avg_price=avg_price)


@app.route('/add', methods=['GET', 'POST'])
def add_plan():
    """添加新计划"""
    if request.method == 'POST':
        name = request.form.get('name')
        symbol = request.form.get('symbol')
        target_amount = request.form.get('target_amount')
        frequency = request.form.get('frequency')
        notes = request.form.get('notes')

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO plans (name, symbol, target_amount, frequency, notes)
            VALUES (?, ?, ?, ?, ?)
        ''', (name, symbol.upper(), float(target_amount) if target_amount else None,
              frequency, notes))
        conn.commit()
        conn.close()

        return redirect(url_for('index'))

    return render_template('add_plan.html')


@app.route('/plan/<int:plan_id>/edit', methods=['GET', 'POST'])
def edit_plan(plan_id):
    """编辑计划"""
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'POST':
        name = request.form.get('name')
        symbol = request.form.get('symbol')
        target_amount = request.form.get('target_amount')
        frequency = request.form.get('frequency')
        status = request.form.get('status')
        notes = request.form.get('notes')

        cursor.execute('''
            UPDATE plans
            SET name=?, symbol=?, target_amount=?, frequency=?, status=?, notes=?
            WHERE id=?
        ''', (name, symbol.upper(), float(target_amount) if target_amount else None,
              frequency, status, notes, plan_id))
        conn.commit()
        conn.close()

        return redirect(url_for('plan_detail', plan_id=plan_id))

    cursor.execute('SELECT * FROM plans WHERE id = ?', (plan_id,))
    plan = cursor.fetchone()
    conn.close()

    return render_template('edit_plan.html', plan=plan)


@app.route('/plan/<int:plan_id>/invest', methods=['POST'])
def add_investment(plan_id):
    """添加定投记录"""
    amount = request.form.get('amount')
    price = request.form.get('price')
    invest_date = request.form.get('invest_date')
    notes = request.form.get('notes')

    # 计算购买数量
    quantity = float(amount) / float(price)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO investments (plan_id, amount, price, quantity, invest_date, notes)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (plan_id, float(amount), float(price), quantity, invest_date, notes))
    conn.commit()
    conn.close()

    return redirect(url_for('plan_detail', plan_id=plan_id))


@app.route('/investment/<int:investment_id>/delete', methods=['POST'])
def delete_investment(investment_id):
    """删除定投记录"""
    conn = get_db()
    cursor = conn.cursor()

    # 获取plan_id
    cursor.execute('SELECT plan_id FROM investments WHERE id = ?', (investment_id,))
    result = cursor.fetchone()
    plan_id = result['plan_id'] if result else None

    if plan_id:
        cursor.execute('DELETE FROM investments WHERE id=?', (investment_id,))
        conn.commit()

    conn.close()

    if plan_id:
        return redirect(url_for('plan_detail', plan_id=plan_id))
    return redirect(url_for('index'))


@app.route('/plan/<int:plan_id>/delete', methods=['POST'])
def delete_plan(plan_id):
    """删除计划"""
    conn = get_db()
    cursor = conn.cursor()

    # 删除相关的定投记录
    cursor.execute('DELETE FROM investments WHERE plan_id=?', (plan_id,))
    cursor.execute('DELETE FROM plans WHERE id=?', (plan_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('index'))


@app.route('/calculator')
def calculator():
    """定投计算器"""
    return render_template('calculator.html')


@app.route('/api/calculate', methods=['POST'])
def api_calculate():
    """定投计算API"""
    data = request.get_json()

    monthly_amount = float(data.get('monthly_amount', 0))
    duration_months = int(data.get('duration_months', 12))
    expected_return = float(data.get('expected_return', 0))

    total_invested = monthly_amount * duration_months
    final_value = total_invested * (1 + expected_return / 100)
    profit = final_value - total_invested

    return jsonify({
        'total_invested': round(total_invested, 2),
        'final_value': round(final_value, 2),
        'profit': round(profit, 2),
        'roi': round((profit / total_invested * 100) if total_invested > 0 else 0, 2)
    })


if __name__ == '__main__':
    # 初始化数据库
    init_db()
    print("=" * 60)
    print("定投记录本启动成功！")
    print("访问地址: http://localhost:5002")
    print("定投改变命运！")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5002)
