from flask import Flask, render_template, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import case,func,or_,create_engine
import pandas as pd
import pymysql
import os
import openpyxl
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error, r2_score
import matplotlib
matplotlib.use('Agg')  # Use 'Agg' backend to avoid GUI-related issues
import matplotlib.pyplot as plt
#import statsmodels.api as sm
from scipy.stats import zscore
import numpy as np
import io
import base64
import statsmodels.api as sm
pymysql.install_as_MySQLdb()
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:mysql@localhost:3306/rigsoft'
engine=create_engine("mysql+pymysql://root@127.0.0.1/rigsoft",pool_pre_ping=True)  # SQLite database
db=SQLAlchemy(app)

class info(db.Model):
    __tablename__ = 'info'
    id = db.Column(db.Integer,primary_key=True)
    Depth = db.Column(db.Float)
    ROP = db.Column(db.Float)
    weightonbit= db.Column(db.Float)
    
   
    pumppress = db.Column(db.Float)
   
    surfacetorque = db.Column(db.Float)
    rotaryspeed = db.Column(db.Float)
    Lithology=db.Column(db.Integer)
    Bitcondition=db.Column(db.Integer)

    def __init__(self,Depth,ROP,weightonbit,pumppress,surfacetorque,rotaryspeed,Lithology,Bitcondition):
        self.Depth = Depth
        self.ROP=ROP
        self.weightonbit = weightonbit
        
        self.pumppress=pumppress
        
        self.surfacetorque=surfacetorque
        self.rotaryspeed=rotaryspeed
        self.Lithology=Lithology
        self.Bitcondition=Bitcondition
with app.app_context():
    db.create_all()
@app.route('/',methods=['GET','POST'])
def file():
  if request.method == 'POST':
        
        file = request.files['file']
        if file.filename == '':
            return 'No selected file'
        if file:
           
            df = pd.read_excel(file)
            for index, row in df.iterrows():
                add_info = info(
                    Depth=row['Depth(ft)'],
                    ROP=row["ROP(1 ft)"],
                    weightonbit=row['weight on bit (k-lbs)'],
                    
                    pumppress=row['Pump Press (psi)'],
                   
                    surfacetorque=row['Surface Torque (KPa)'],
                    rotaryspeed=row['Rotary Speed (rpm)'],
                    Lithology=row['Lithology'],
                    Bitcondition=row['Bit Condition']
                    )
                db.session.add(add_info)
            db.session.commit()
            
            return 'File successfully uploaded and data added to database'
  return render_template('index.html')
def filter_data(info_dataframe, phase):
    if phase == 17.5:
        condition = (info_dataframe['Depth'] <= 342.65)
    elif phase == 12.25:
        condition = (info_dataframe['Depth'] >= 343) & (info_dataframe['Depth'] <= 2172)
    elif phase == 8.5:
        condition = (info_dataframe['Depth'] >= 2173) & (info_dataframe['Depth'] < 7536)
    else:
        return None
    return info_dataframe[condition]

def train_model(filtered_dataframe, model_type):
    filtered_dataframe=filtered_dataframe.drop('id',axis=1)
    filtered_dataframe['z_Score_ROP'] = zscore(filtered_dataframe['ROP'])
    filtered_dataframe = filtered_dataframe[(filtered_dataframe['z_Score_ROP'] <= 3.0) & (filtered_dataframe['z_Score_ROP'] >= -3.0)]
    filtered_dataframe = filtered_dataframe.drop('z_Score_ROP', axis=1)
    X = filtered_dataframe.drop('ROP', axis=1)
    y = filtered_dataframe['ROP']
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, train_size=0.8, random_state=42)

    if model_type == 'rf':
        model = RandomForestRegressor(n_estimators=100, random_state=42)
    elif model_type == 'lr':
        #filtered_dataframe['z_Score_ROP'] = zscore(filtered_dataframe['ROP'])
        #filtered_dataframe = filtered_dataframe[(filtered_dataframe['z_Score_ROP'] <= 3.0) & (filtered_dataframe['z_Score_ROP'] >= -3.0)]
        #filtered_dataframe = filtered_dataframe.drop('z_Score_ROP', axis=1)
        #X = filtered_dataframe.drop(['ROP'], axis=1)
        #y = filtered_dataframe['ROP']
        #X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, train_size=0.8)
        model=LinearRegression()

    model.fit(X_train, y_train)
    r_squared = model.score(X, y)
    print(r_squared)
    return model

@app.route('/prediction', methods=['POST'])
def prediction():
    if request.method == 'POST':
        phase = float(request.form['wellphase'])
        model_type = request.form['model']
        Depth = float(request.form['d'])
        weight_on_bit = float(request.form['wob'])
        Pump_press = float(request.form['pp'])
        Surface_torque = float(request.form['st'])
        Rotary_speed = float(request.form['rs'])
        Lithology=float(request.form['l'])
        Bitcondition=float(request.form['bc'])
        testing_data = np.array([Depth, weight_on_bit, Pump_press, Surface_torque, Rotary_speed,Lithology,Bitcondition]).reshape(1, -1)
        try:
            info_dataframe = pd.read_sql_table('info', db.engine)
        
            filtered_dataframe = filter_data(info_dataframe, phase)
            lithology_at_depth = filtered_dataframe.loc[filtered_dataframe['Depth'].astype(int) == Depth, 'Lithology'].values
            bitcondition_at_depth = filtered_dataframe.loc[filtered_dataframe['Depth'].astype(int) == Depth, 'Bitcondition'].values
            #filtered_dataframe=filtered_dataframe.drop(['Lithology','Bitcondition'],axis=1)
        
            if filtered_dataframe is not None:
                model = train_model(filtered_dataframe, model_type)
                y_pred = model.predict(testing_data)
                y_pred=round(y_pred[0],2)
                #print(lithology_at_depth)
                #rop=(Lithology/lithology_at_depth)*y_pred*0.3
                #new_rop=(bitcondition_at_depth/Bitcondition)*rop*0.2
            
                return render_template('index.html', my_variable=y_pred)
        except:
            return 'Enter Depth  without decimals'
@app.route('/show_img', methods=['POST'])
def show_img():
    info_dataframe = pd.read_sql_table('info', db.engine)
    fig,ax1=plt.subplots(figsize=(4, 12))
    ax1.plot(info_dataframe['ROP'],info_dataframe['Depth'],c='r',linewidth=0.5)
    ax1.invert_yaxis()
    plt.xlabel('ROP')
    plt.ylabel('Depth')
    plt.title('Offset well pason # 58-32 Depth vs ROP')
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    image_base64 = base64.b64encode(buf.read()).decode('utf-8')
    img_data = f"data:image/png;base64,{image_base64}"
    return render_template('index.html', img_data=img_data)
@app.route('/simulation', methods=['POST'])
def simulation():
    file = request.files['file']
    df = pd.read_excel(file)
    predictions = []
    depth=[]
    weight=[]
    press=[]
    torque=[]
    speed=[]
    lithology=[]
    bitcondition=[]
    sum=0
    for index, row in df.iterrows():
        Depth=row['Depth(ft)']
                    
        weightonbit=row['weight on bit (k-lbs)']
                    
        pumppress=row['Pump Press (psi)']
                   
        surfacetorque=row['Surface Torque (KPa)']
        rotaryspeed=row['Rotary Speed (rpm)']
        bit=row['Bit Condition']
        lith=row['Lithology']
        depth.append(Depth)
        weight.append(weightonbit)
        press.append(pumppress)
        torque.append(surfacetorque)
        speed.append(rotaryspeed)
        bitcondition.append(bit)
        lithology.append(lith)
        info_dataframe = pd.read_sql_table('info', db.engine)

        phase_eval=phase(Depth)
        filtered_dataframe = filter_data(info_dataframe, phase_eval)
        #filtered_dataframe=filtered_dataframe.drop(['Lithology','Bitcondition'],axis=1)
        testing_data = np.array([Depth, weightonbit, pumppress, surfacetorque, rotaryspeed,lith,bit]).reshape(1, -1)
        model_type='rf'
        model = train_model(filtered_dataframe, model_type)
        
        y_pred = model.predict(testing_data)

        y_pred=round(y_pred[0],2)
        sum=sum+(1/y_pred)
        
        #print(y_pred)
        predictions.append(y_pred)
    return render_template('index.html',preds=predictions,d=depth,w=weight,p=press,t=torque,s=speed,sum=round(sum,2))
def phase(depth):
    if depth <= 342.65:
        phase = 17.5
    elif 343 <= depth <= 2172:
        phase = 12.25
    elif depth > 2172:
        phase = 8.5
    return phase

if __name__ == '__main__':
    app.run(debug=True, threaded=False)