# input x rows and 1 col of data, time and price
# performs fourier transform
# extrapolates for new equation to get equation of input and future values

import pandas
import numpy
#import pylab
import time
import numba
from numba import njit, jit
from multiprocessing import Pool


# select which file to import
# inputfile = '01merged.csv'
# inputfile = '02merged.csv'
# inputfile = '03merged.csv'
inputfile = 'SPX_01dayTOTAL.csv'
# inputfile = 'SPX_01hrTOTAL.csv'
# inputfile = 'SPX_10minTOTAL.csv'
# inputfile = 'VIX_10minTOTAL.csv'
# inputfile = 'SPX_05minTOTAL.csv'

print(f"Load File: {time.time()}")
# read in csv
df_csv = pandas.read_csv(inputfile)
# determine size of dataframe
num_rows, num_cols = df_csv.shape
# number of time units to predict ie 1 unit can be 1 day, 1hr, 10min, 1min, etc
n_predict = 2000
# start position on which index, typically this stays at zero bc we want to used the whole historical data set
index_start = 0
# filter, accepting only the highest value frequency signals
n_topsignals = int(num_rows*0.70)

# training window size, typically it is the whole historical data set
n_train = num_rows

@jit(nopython=True, parallel=True)
def fast_cosine(ampli, freq, t, phase):
    return ampli * numpy.cos(2 * numpy.pi * freq * t + phase)

@jit(nopython=True, parallel=True)
def fast_add(a, b):
    return numpy.add(a,b)

@jit(nopython=True, parallel=True)
def fast_divide(a, b):
    return numpy.divide(a,b)

# function to map out the strongest freuquency signals
def top_signals(array):
    df = pandas.DataFrame(array, dtype = float)
    top_ten_bools = pandas.DataFrame(index=df.index, columns=df.columns)
    for col in df.columns:
        top_ten_bools[col] = df[col].nlargest(n_topsignals).isin(df[col]).astype(int)
    return top_ten_bools.replace(numpy.nan,0).values





print(f"Find Percentages: {time.time()}")
# normalized values from price to percent values
df_percentage = df_csv.iloc[:, 2:].pct_change().replace(numpy.nan,0).mul(100)
print(f"Done Percentages: {time.time()}")
# grab desired items
# training is used for calculations
# history is used for comparisons
val_training = df_csv.iloc[index_start:(index_start+n_train), 2:]

val_normtraining = df_percentage.iloc[index_start:(index_start+n_train),:]

num_trainingrows, num_trainingcols = val_training.shape

# val_history = df_csv.iloc[index_start:(index_start+n_train+n_predict), 2:]

# val_normhistory = df_percentage.iloc[index_start:(index_start+n_train+n_predict),:]
print(f"Find FFT: {time.time()}")
# performs the FFT on the historical data aka training data
fft_val_normtraining = numpy.fft.fft(val_normtraining, axis=0 )
# acquires Power Spectrum Density values
PSD_array = fft_val_normtraining * numpy.conj(fft_val_normtraining) / n_train
print(f"Done FFT: {time.time()}")
# L = numpy.arange(1, numpy.floor(n_train/2),dtype = int)


print(f"Start Filtering: {time.time()}")
filter_index = top_signals(PSD_array)

# filter index hold binary true/false of which frequency channels to keep and discard
# filter_index * fft_val_normtraining is the gives us the new FFT of what we would like to keep
# newnormtraining for some reason is not used
PSDclean = PSD_array*filter_index
fft_newnormtraining = filter_index * fft_val_normtraining
newnormtraining = numpy.fft.ifft(fft_newnormtraining)
print(f"Done Filtering: {time.time()}")


f = numpy.fft.fftfreq(n_train)

t = numpy.arange(0, n_train + n_predict)


print(f"Find Restored Sig: {time.time()}")
# extrapolate the new cosine and sine equation and find future values for price percentage signal
# restored_sig = numpy.zeros((n_train+n_predict))


@jit(nopython=True, parallel=True)
def go_fastloop(a,b):
    out = numpy.zeros((b + n_predict))
    for i in range(a, b):
        ampli = (numpy.absolute(fft_newnormtraining[i]) / n_train)[0]
        phase = numpy.angle(fft_newnormtraining[i])[0]
        out+= ampli * numpy.cos(2 * numpy.pi * f[i] * t + phase)
    return out

restored_sig = go_fastloop(0, n_train)

# for i in range(0, n_train):
#     ampli = (numpy.absolute(fft_newnormtraining[i]) / n_train)[0]
#     phase = numpy.angle(fft_newnormtraining[i])[0]
#     ff = f[i]
#     ans = fast_cosine(ampli, t, ff, phase)
#     restored_sig = fast_add(restored_sig,ans)

print(f"Done Restored Sig: {time.time()}")
print(f"Find Prediction: {time.time()}")
# used to fill dataframe so we can plot historical with future prices
val_predictiontop = val_training[:n_train]

val_predictionbot = numpy.zeros((n_predict,1))
for x in range(0, n_predict):
    if x == 0:
        val_predictionbot[x] = numpy.array(val_predictiontop.iloc[n_train-1])*(1+restored_sig[n_train+x]/100)
    else:
        val_predictionbot[x] = val_predictionbot[x-1]*(1+restored_sig[n_train+x]/100)
colname = val_predictiontop.columns.tolist()
val_predictionbot = pandas.DataFrame((val_predictionbot)).rename(columns={0:colname[0]})

val_prediction = val_predictiontop.append(val_predictionbot, ignore_index=True)
print(f"Done Prediction: {time.time()}")
print(f"Start Plotting: {time.time()}")


# plotting
num_predictionrows, num_predictioncols = val_prediction.shape

# pylab.figure(figsize=(17,11))
# pylab.plot(numpy.arange(0, num_trainingrows), val_training.iloc[:,:], color = 'c', linewidth = 5, label = 'history')
# pylab.plot(numpy.arange(0, num_predictionrows), val_prediction.iloc[:,:], color = 'r', linewidth = 2, label = 'predict')
# pylab.axvline(x=n_train, color='black', ls='--')
# # pylab.title('Price Prediction of '+ str(column_names[j+2]))
# pylab.ylabel('Price')
# pylab.xlabel('Time')
# pylab.legend()
# # pylab.savefig('C:/Users/Derrr/Desktop/pythonout/prediction_' + str(column_names[j + 2]) + '.jpg')
#
#
#
# pylab.show()
# print(f"Done Plotting: {time.time()}")